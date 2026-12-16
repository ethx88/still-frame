import Foundation

private enum Event {
    case screen(Int, ready: Bool)
    case timer(Int, ready: Bool)
    case tail(Int)
    case audio(Int, ready: Bool)
}

private struct Accepted: Equatable {
    let kind: Int
    let pts: Int
}

// Only the current writer rules, under a deterministic synthetic clock. The
// same fixture is replayed with and without observation attached.
private struct Replay {
    var flow: ScreenWriterOutcomes<Int>?
    var lastPicture: Int?
    var lastAudio: Int?
    var pressure = WriterPressure()
    init(observed: Bool) { flow = observed ? ScreenWriterOutcomes<Int>() : nil }

    mutating func event(_ event: Event) -> Accepted? {
        switch event {
        case let .screen(pts, ready):
            return picture(.source, pts, ready: ready)
        case let .timer(now, ready):
            guard let lastPicture, now-lastPicture > 1_000 else { return nil }
            return picture(.interleaveHold, now-200, ready: ready)
        case let .tail(pts):
            guard let lastPicture, pts > lastPicture else { return nil }
            return picture(.stopTail, pts, ready: true)
        case let .audio(pts, ready):
            if let lastAudio, pts <= lastAudio { return nil }
            guard ready else { pressure.skip(video: false); return nil }
            lastAudio = pts
            return Accepted(kind: 3, pts: pts)
        }
    }

    private mutating func picture(_ origin: ScreenPictureOrigin, _ pts: Int, ready: Bool) -> Accepted? {
        if let lastPicture, pts <= lastPicture {
            flow?.rejectedTimestamp(origin, pts: pts, laterThan: >)
            return nil
        }
        guard ready else {
            pressure.skip(video: true)
            flow?.pressure(origin)
            return nil
        }
        lastPicture = pts
        flow?.wrote(origin, pts: pts)
        return Accepted(kind: origin == .source ? 0 : origin == .interleaveHold ? 1 : 2, pts: pts)
    }
}

@main
private struct ScreenFlowTests {
    static func main() throws {
        var saturated = UInt32.max-1
        incrementCaptureCount(&saturated)
        incrementCaptureCount(&saturated)
        precondition(saturated == UInt32.max)
        try oldShapeAndPrivacy()
        lateRealFramesAndHolds()
        pressureAndOrdering()
        longReadOnlyReplay()
        print("PASS: portable screen flow (saturation, optional schema/privacy, delayed real frame/hold, pressure, 7200-motion parity).")
    }

    static func oldShapeAndPrivacy() throws {
        let decoder = JSONDecoder(), encoder = JSONEncoder()
        let old = Data(#"{"width":320,"height":180,"duration":2,"events":[],"writerPressure":{"screen":{"skippedVideoFrames":1,"skippedAudioBuffers":2}}}"#.utf8)
        let oldMeta = try decoder.decode(CaptureMetadata.self, from: old)
        precondition(oldMeta.screenFlow == nil)
        let encodedOld = try JSONSerialization.jsonObject(with: encoder.encode(oldMeta)) as! [String: Any]
        precondition(encodedOld["screenFlow"] == nil)
        var signals = ScreenCaptureSignals()
        signals.completed(); signals.completed(); signals.excluded()
        var real = ScreenWriterOutcomes<Int>()
        real.wrote(.source, pts: 1_234_567_890)
        let flow = ScreenCaptureFlow(signals: signals, writer: real.counts)
        let next = CaptureMetadata(width: oldMeta.width, height: oldMeta.height, duration: oldMeta.duration,
                                   events: oldMeta.events, writerPressure: oldMeta.writerPressure, screenFlow: flow)
        let bytes = try encoder.encode(next)
        let received = try decoder.decode(CaptureMetadata.self, from: bytes)
        precondition(received.writerPressure?["screen"]?.skippedAudioBuffers == 2)
        precondition(received.screenFlow?.signals.complete == 2 && received.screenFlow?.signals.outsideRecording == 1)
        precondition(received.screenFlow?.writer.sourceWritten == 1)
        var encodedNew = try JSONSerialization.jsonObject(with: bytes) as! [String: Any]
        let fields = encodedNew.removeValue(forKey: "screenFlow") as! [String: [String: NSNumber]]
        precondition(NSDictionary(dictionary: encodedNew).isEqual(to: encodedOld))
        precondition(Set(fields.keys) == ["signals", "writer"])
        precondition(Set(fields["signals"]!.keys) == ["complete", "outsideRecording"])
        precondition(Set(fields["writer"]!.keys) == [
          "sourceWritten","sourcePressure","sourceTimestampRejected","sourceOvertakenByHold",
          "interleaveHeldWritten","stopTailWritten","holdPressure","holdTimestampRejected"])
        precondition(!String(decoding: bytes, as: UTF8.self).contains("1234567890"))
        precondition(MemoryLayout<ScreenWriterOutcomeCounts>.size == 32)
        precondition(MemoryLayout<ScreenCaptureSignals>.size == 8)
    }

    static func lateRealFramesAndHolds() {
        for pts in [800,816,817] {
            var r = Replay(observed: true)
            precondition(r.event(.screen(0, ready: true)) == Accepted(kind: 0, pts: 0))
            precondition(r.event(.timer(1_000, ready: true)) == nil)
            precondition(r.event(.timer(1_016, ready: true)) == Accepted(kind: 1, pts: 816))
            let real = r.event(.screen(pts, ready: true))
            precondition(real == (pts > 816 ? Accepted(kind: 0, pts: pts) : nil))
            precondition(r.flow?.counts.sourceOvertakenByHold == (pts <= 816 ? 1 : 0))
            precondition(r.pressure.skippedVideoFrames == 0)
            precondition(r.event(.tail(1_317)) == Accepted(kind: 2, pts: 1_317))
            precondition(r.flow?.counts.interleaveHeldWritten == 1 && r.flow?.counts.stopTailWritten == 1)
        }
        var early = Replay(observed: true)
        _ = early.event(.screen(0, ready: true))
        precondition(early.event(.screen(800, ready: true)) == Accepted(kind: 0, pts: 800))
        precondition(early.event(.timer(1_016, ready: true)) == nil)
        precondition(early.flow?.counts.sourceOvertakenByHold == 0)
    }

    static func pressureAndOrdering() {
        var r = Replay(observed: true)
        _ = r.event(.screen(0, ready: true))
        precondition(r.event(.timer(1_016, ready: false)) == nil)
        precondition(r.event(.screen(800, ready: false)) == nil)
        precondition(r.event(.screen(801, ready: true)) == Accepted(kind: 0, pts: 801))
        precondition(r.event(.screen(800, ready: true)) == nil)
        precondition(r.event(.screen(801, ready: false)) == nil)
        _ = r.event(.audio(820, ready: false))
        precondition(r.flow?.counts.sourceTimestampRejected == 2)
        precondition(r.flow?.counts.sourceOvertakenByHold == 0)
        precondition(r.flow?.counts.sourcePressure == 1 && r.flow?.counts.holdPressure == 1)
        precondition(r.pressure.skippedVideoFrames == 2 && r.pressure.skippedAudioBuffers == 1)
        var portable = ScreenWriterOutcomes<Int>()
        portable.rejectedTimestamp(.stopTail, pts: 100, laterThan: >)
        precondition(portable.counts.holdTimestampRejected == 1)
    }

    static func longReadOnlyReplay() {
        var original = Replay(observed: false), instrumented = Replay(observed: true)
        var screen = 0, audio = 0
        func both(_ e: Event) {
            let a = original.event(e), b = instrumented.event(e)
            precondition(a == b, "Observing outcomes changed the writer decision.")
            if let a { if a.kind == 3 { audio += 1 } else { screen += 1 } }
        }
        for i in 0..<7200 {
            let pts = i*1_000/60
            both(.screen(pts, ready: i%401 != 0))
            both(.audio(pts+1, ready: true))
        }
        precondition(screen == 7182 && audio == 7200)
        precondition(instrumented.flow?.counts.sourceWritten == 7182)
        precondition(instrumented.flow?.counts.sourcePressure == 18)
        precondition(instrumented.flow?.counts.sourceOvertakenByHold == 0)
        precondition(instrumented.pressure.skippedVideoFrames == original.pressure.skippedVideoFrames)
        precondition(original.flow == nil)
    }
}
