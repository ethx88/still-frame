import AVFoundation
import AudioToolbox
import CoreMedia
import CoreVideo
import Foundation
import ScreenCaptureKit

func hostTime() -> CMTime { CMClockGetTime(CMClockGetHostTimeClock()) }

/// Normalize samples from the stream's and the camera's clocks to one recording epoch.
private func hostPTS(_ sample: CMSampleBuffer, clock: CMClock?) -> CMTime {
    let pts = sample.presentationTimeStamp
    guard let clock else { return pts }
    return CMSyncConvertTime(pts, from: clock, to: CMClockGetHostTimeClock())
}

private func retime(_ sample: CMSampleBuffer, to pts: CMTime) throws -> CMSampleBuffer {
    let offset = CMTimeSubtract(pts, sample.presentationTimeStamp)
    if CMTimeCompare(offset, .zero) == 0 { return sample }
    var timings = try sample.sampleTimingInfos()
    for i in timings.indices {
        timings[i].presentationTimeStamp = CMTimeAdd(timings[i].presentationTimeStamp, offset)
        if timings[i].decodeTimeStamp.isValid {
            timings[i].decodeTimeStamp = CMTimeAdd(timings[i].decodeTimeStamp, offset)
        }
    }
    return try CMSampleBuffer(copying: sample, withNewTiming: timings)
}

/// Every operation on the writer and its inputs runs on Recording.queue.
private final class MovieFile {
    let writer: AVAssetWriter
    private let video: AVAssetWriterInput?
    private let audio: AVAssetWriterInput?
    private let frameStep: CMTime
    private let repeatLast: Bool
    private var retainedFrame: CMSampleBuffer?
    private(set) var lastPicture: CMTime?
    private(set) var lastSound: CMTime?
    private(set) var pressure = WriterPressure()
    private(set) var screenFlow: ScreenWriterOutcomes<CMTime>?

    init(url: URL, size: FrameSize?, fps: Int, audioChannels: Int, start: CMTime,
         repeatLast: Bool = false, countScreenFlow: Bool = false) throws {
        let asset = try AVAssetWriter(outputURL: url, fileType: size == nil ? .m4a : .mov)
        self.writer = asset
        self.frameStep = CMTime(value: 1, timescale: CMTimeScale(fps))
        self.repeatLast = repeatLast
        self.screenFlow = countScreenFlow ? ScreenWriterOutcomes<CMTime>() : nil

        func input(_ type: AVMediaType, settings: [String: Any]) throws -> AVAssetWriterInput {
            let result = AVAssetWriterInput(mediaType: type, outputSettings: settings)
            result.expectsMediaDataInRealTime = true
            guard asset.canAdd(result) else {
                throw CaptureError("Không tạo được đường ghi \(type.rawValue) cho \(url.lastPathComponent).")
            }
            asset.add(result)
            return result
        }

        if let size {
            let bitrate = max(1_000_000, min(58_000_000, size.width * size.height * fps / 7))
            let compression: [String: Any] = [
                AVVideoAverageBitRateKey: bitrate,
                AVVideoExpectedSourceFrameRateKey: fps,
                AVVideoMaxKeyFrameIntervalKey: fps * 2,
                AVVideoAllowFrameReorderingKey: false
            ]
            video = try input(.video, settings: [
                AVVideoCodecKey: AVVideoCodecType.h264,
                AVVideoWidthKey: size.width, AVVideoHeightKey: size.height,
                AVVideoCompressionPropertiesKey: compression
            ])
        } else { video = nil }

        if audioChannels > 0 {
            audio = try input(.audio, settings: [
                AVFormatIDKey: kAudioFormatMPEG4AAC, AVSampleRateKey: 48_000,
                AVNumberOfChannelsKey: audioChannels, AVEncoderBitRateKey: audioChannels == 1 ? 96_000 : 192_000
            ])
        } else { audio = nil }
        guard asset.startWriting() else {
            throw CaptureError(asset.error?.localizedDescription ?? "Không ghi được \(url.lastPathComponent).")
        }
        // An empty edit preserves late-starting camera and audio, rather than shifting them to 0.
        asset.startSession(atSourceTime: start)
    }

    var error: CaptureError {
        CaptureError(writer.error?.localizedDescription ?? "Không ghi được \(writer.outputURL.lastPathComponent).")
    }

    func append(_ sample: CMSampleBuffer, video isVideo: Bool, pts: CMTime,
                origin: ScreenPictureOrigin = .source) throws {
        guard writer.status == .writing else { throw error }
        guard let input = isVideo ? video : audio else { return }
        if let previous = isVideo ? lastPicture : lastSound, pts <= previous {
            if isVideo { screenFlow?.rejectedTimestamp(origin, pts: pts, laterThan: { $0 > $1 }) }
            return
        }
        // Backpressure may drop video frames, but preserve their true elapsed times.
        guard input.isReadyForMoreMediaData else {
            pressure.skip(video: isVideo)
            if isVideo { screenFlow?.pressure(origin) }
            return
        }
        let adjusted = try retime(sample, to: pts)
        guard input.append(adjusted) else { throw error }
        if isVideo {
            lastPicture = pts
            if repeatLast { retainedFrame = adjusted }
            screenFlow?.wrote(origin, pts: pts)
        } else {
            lastSound = pts
        }
    }

    /// Keep the screen track interleaved with system audio even while its contents are static.
    func extendStillFrame(until now: CMTime) throws {
        if let retainedFrame, let lastPicture, CMTimeSubtract(now, lastPicture).seconds > 1 {
            try append(retainedFrame, video: true, pts: CMTimeSubtract(now, CMTime(value: 1, timescale: 5)),
                       origin: .interleaveHold)
        }
    }

    func seal(at end: CMTime, group: DispatchGroup) throws {
        guard writer.status == .writing else { throw error }
        guard video == nil || lastPicture != nil, video != nil || lastSound != nil else {
            writer.cancelWriting()
            throw CaptureError("Không có dữ liệu cho \(writer.outputURL.lastPathComponent).")
        }
        // ScreenCaptureKit suppresses identical frames; a static final screen still needs duration.
        let tail = CMTimeSubtract(end, frameStep)
        if let retainedFrame, let previous = lastPicture, tail > previous {
            for _ in 0..<50 {
                if video?.isReadyForMoreMediaData == true || writer.status != .writing { break }
                Thread.sleep(forTimeInterval: 0.005)
            }
            try append(retainedFrame, video: true, pts: tail, origin: .stopTail)
            // Under sustained pressure the synthetic tail may still be skipped.
            // Never cancel an otherwise usable screen file over a held frame:
            // the renderer also extends the last frame to the metadata duration.
            guard writer.status == .writing else { throw error }
        }
        self.retainedFrame = nil
        writer.endSession(atSourceTime: end)
        video?.markAsFinished()
        audio?.markAsFinished()
        group.enter()
        writer.finishWriting(completionHandler: { group.leave() })
    }
}

struct RecordingResult {
    let duration: Double
    let warnings: [String]
}

final class Recording: NSObject, SCStreamOutput, SCStreamDelegate, AVCaptureVideoDataOutputSampleBufferDelegate {
    let queue = DispatchQueue(label: "com.stillframe.studio.capture.samples", qos: .userInitiated)
    private let options: Options
    private let size: FrameSize
    private let pointer: CursorSampler
    private let onStart: () -> Void
    private let onFailure: (Error) -> Void

    // Set before startRunning and never changed, to convert camera sample timestamps.
    weak var cameraSession: AVCaptureSession?
    private var epoch: CMTime?
    private var stopAt: CMTime?
    private var timer: DispatchSourceTimer?
    private var screen: MovieFile?
    private var microphone: MovieFile?
    private var camera: MovieFile?
    private var failure: Error?
    private var sealed = false
    private var micError: Error?
    private var cameraError: Error?
    private var screenSignals: ScreenCaptureSignals?
    private lazy var micURL = options.directory.appendingPathComponent("mic-\(UUID().uuidString).partial.m4a")
    private lazy var cameraURL = options.directory.appendingPathComponent("camera-\(UUID().uuidString).partial.mov")

    init(_ options: Options, plan: CapturePlan, onStart: @escaping () -> Void, onFailure: @escaping (Error) -> Void) {
        self.options = options
        self.size = plan.size
        self.pointer = CursorSampler(plan: plan)
        self.screenSignals = ProcessInfo.processInfo.environment["STILLFRAME_CAPTURE_FLOW"] == "1" ?
            ScreenCaptureSignals() : nil
        self.onStart = onStart
        self.onFailure = onFailure
    }

    private func fail(_ error: Error) {
        guard !sealed, failure == nil else { return }
        failure = error
        onFailure(error)
    }

    func stream(_ stream: SCStream, didStopWithError error: Error) {
        queue.async {
            if self.stopAt == nil { self.fail(error) }
        }
    }

    private func begin(at start: CMTime) throws {
        screen = try MovieFile(url: options.directory.appendingPathComponent("screen.mov"),
                               size: size, fps: options.fps, audioChannels: options.systemAudio ? 2 : 0,
                               start: start, repeatLast: true, countScreenFlow: screenSignals != nil)
        epoch = start
        pointer.sample(at: 0)
        let timer = DispatchSource.makeTimerSource(queue: queue)
        timer.schedule(deadline: .now() + .milliseconds(16), repeating: .nanoseconds(1_000_000_000 / 60),
                       leeway: .milliseconds(2))
        timer.setEventHandler { [weak self] in
            guard let self, self.stopAt == nil, !self.sealed, self.failure == nil else { return }
            let now = hostTime()
            self.pointer.sample(at: CMTimeSubtract(now, start).seconds)
            do { try self.screen?.extendStillFrame(until: now) }
            catch { self.fail(error) }
        }
        self.timer = timer
        timer.resume()
    }

    private func accepts(_ pts: CMTime) -> Bool {
        guard pts.isNumeric, let epoch, pts >= epoch else { return false }
        if let stopAt, pts >= stopAt { return false }
        return true
    }

    func stream(_ stream: SCStream, didOutputSampleBuffer sample: CMSampleBuffer, of type: SCStreamOutputType) {
        guard sample.isValid, !sealed, failure == nil else { return }
        let pts = hostPTS(sample, clock: stream.synchronizationClock)
        guard pts.isNumeric else { return }
        do {
            switch type {
            case .screen:
                guard sample.imageBuffer != nil,
                      let info = CMSampleBufferGetSampleAttachmentsArray(sample, createIfNecessary: false)
                            as? [[SCStreamFrameInfo: Any]],
                      let status = info.first?[.status] as? Int, SCFrameStatus(rawValue: status) == .complete
                else { return }
                screenSignals?.completed()
                if epoch == nil, stopAt == nil { try begin(at: pts) }
                guard accepts(pts), let screen else {
                    screenSignals?.excluded()
                    return
                }
                let first = screen.lastPicture == nil
                try screen.append(sample, video: true, pts: pts)
                if first && screen.lastPicture != nil { onStart() }
            case .audio:
                guard options.systemAudio, accepts(pts) else { return }
                try screen?.append(sample, video: false, pts: pts)
            case .microphone:
                guard options.microphone != nil, micError == nil, accepts(pts), let epoch else { return }
                if microphone == nil {
                    microphone = try MovieFile(url: micURL,
                                               size: nil, fps: options.fps, audioChannels: 1, start: epoch)
                }
                try microphone?.append(sample, video: false, pts: pts)
            @unknown default: break
            }
        } catch {
            if type == .microphone { micError = error }
            else { fail(error) }
        }
    }

    func captureOutput(_ output: AVCaptureOutput, didOutput sampleBuffer: CMSampleBuffer,
                       from connection: AVCaptureConnection) {
        guard !sealed, failure == nil, cameraError == nil, let epoch, sampleBuffer.isValid,
              let buffer = sampleBuffer.imageBuffer else { return }
        let pts = hostPTS(sampleBuffer, clock: cameraSession?.synchronizationClock)
        guard accepts(pts) else { return }
        do {
            if camera == nil {
                let actual = FrameSize(width: CVPixelBufferGetWidth(buffer), height: CVPixelBufferGetHeight(buffer))
                camera = try MovieFile(url: cameraURL,
                                       size: actual, fps: 30, audioChannels: 0, start: epoch)
            }
            try camera?.append(sampleBuffer, video: true, pts: pts)
        } catch { cameraError = error }
    }

    func setStopTime(_ end: CMTime) {
        queue.async {
            self.stopAt = end
            self.timer?.cancel()
            self.timer = nil
        }
    }

    func finish() async throws -> RecordingResult {
        try await withCheckedThrowingContinuation { continuation in
            queue.async { self.seal(continuation) }
        }
    }

    private func seal(_ continuation: CheckedContinuation<RecordingResult, Error>) {
        sealed = true
        timer?.cancel()
        timer = nil
        guard let epoch, let screen, let last = screen.lastPicture else {
            screen?.writer.cancelWriting()
            camera?.writer.cancelWriting()
            microphone?.writer.cancelWriting()
            continuation.resume(throwing: failure ?? CaptureError("Chưa nhận được khung hình nào."))
            return
        }
        let step = CMTime(value: 1, timescale: Int32(options.fps))
        let end = CMTimeMaximum(stopAt ?? hostTime(), CMTimeAdd(last, step))
        let duration = CMTimeSubtract(end, epoch).seconds
        let files = [screen, microphone, camera].compactMap { $0 }
        let group = DispatchGroup()
        for file in files {
            do { try file.seal(at: end, group: group) }
            catch {
                if file.writer.status == .writing { file.writer.cancelWriting() }
                if failure == nil { failure = error }
            }
        }
        var counters = ["screen": screen.pressure]
        if let camera { counters["camera"] = camera.pressure }
        if let microphone { counters["mic"] = microphone.pressure }
        let flow = screenSignals.flatMap { signals in
            screen.screenFlow.map { ScreenCaptureFlow(signals: signals, writer: $0.counts) }
        }
        let metadata = CaptureMetadata(width: size.width, height: size.height, duration: duration,
                                       events: pointer.track.events.filter { $0.t <= duration },
                                       writerPressure: counters, screenFlow: flow)
        group.notify(queue: queue) {
            do {
                if screen.writer.status != .completed { throw screen.error }
                let data = try JSONEncoder().encode(metadata)
                try data.write(to: self.options.directory.appendingPathComponent("events.json"),
                               options: .withoutOverwriting)
                var warnings: [String] = []
                func warn(_ error: Error?) {
                    guard let message = error?.localizedDescription, !warnings.contains(message) else { return }
                    warnings.append(message)
                }
                warn(self.failure)
                warn(self.cameraError)
                warn(self.micError)
                func publish(_ file: MovieFile?, as name: String) {
                    guard let file, file.writer.status == .completed else {
                        warnings.append("Không ghi được " + name + ". Video màn hình vẫn được lưu.")
                        return
                    }
                    do {
                        try FileManager.default.moveItem(at: file.writer.outputURL,
                            to: self.options.directory.appendingPathComponent(name))
                    } catch { warn(error) }
                }
                if self.options.camera != nil { publish(self.camera, as: "camera.mov") }
                if self.options.microphone != nil { publish(self.microphone, as: "mic.m4a") }
                if self.options.systemAudio && screen.lastSound == nil {
                    warnings.append("Không nhận được âm thanh hệ thống.")
                }
                let droppedVideo = files.reduce(0) { $0 + $1.pressure.skippedVideoFrames }
                let droppedAudio = files.reduce(0) { $0 + $1.pressure.skippedAudioBuffers }
                if droppedVideo > 0 || droppedAudio > 0 {
                    let advice = self.options.fps == 60 ? "Hãy thử 30 fps." : "Hãy thử thu nhỏ vùng quay."
                    warnings.append("Bộ ghi đã bỏ qua \(droppedVideo) khung hình và \(droppedAudio) gói âm thanh. " + advice)
                }
                continuation.resume(returning: RecordingResult(duration: duration, warnings: warnings))
            } catch { continuation.resume(throwing: error) }
        }
    }
}
