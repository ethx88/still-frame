import Foundation

struct CaptureError: LocalizedError {
    let message: String
    init(_ message: String) { self.message = message }
    var errorDescription: String? { message }
}

enum Source: Equatable {
    case display(UInt32)
    case window(UInt32)
}

struct Options {
    let directory: URL
    let source: Source
    let region: CGRect?
    let microphone: String?
    let camera: String?
    let systemAudio: Bool
    let fps: Int

    init(_ arguments: [String]) throws {
        var args = arguments[...]
        var values: [String: String] = [:]
        let keys = ["--output", "--display", "--window", "--region", "--mic", "--camera", "--fps"]
        while let key = args.popFirst() {
            guard values[key] == nil else { throw CaptureError("Repeated option: \(key)") }
            if key == "--system-audio" {
                values[key] = "yes"
            } else {
                guard keys.contains(key) else { throw CaptureError("Unknown option: \(key)") }
                guard let value = args.popFirst(), !value.isEmpty, !value.hasPrefix("--") else {
                    throw CaptureError("Expected a value for \(key).")
                }
                values[key] = value
            }
        }
        guard let output = values["--output"] else { throw CaptureError("Missing --output directory.") }
        directory = URL(fileURLWithPath: output, isDirectory: true).standardizedFileURL
        switch (values["--display"], values["--window"]) {
        case (let id?, nil) where UInt32(id) != nil: source = .display(UInt32(id)!)
        case (nil, let id?) where UInt32(id) != nil: source = .window(UInt32(id)!)
        default: throw CaptureError("Choose exactly one --display ID or --window ID.")
        }
        if let value = values["--region"] {
            let parts = value.split(separator: ",", omittingEmptySubsequences: false)
            let coordinates = parts.compactMap { Double($0) }
            guard case .display = source, parts.count == 4, coordinates.count == 4,
                  coordinates.allSatisfy({ $0.isFinite && $0 >= 0 && $0 <= 32768 }),
                  coordinates[2] >= 2, coordinates[3] >= 2 else {
                throw CaptureError("Use --region x,y,width,height in points on a display.")
            }
            region = CGRect(x: coordinates[0], y: coordinates[1], width: coordinates[2], height: coordinates[3])
        } else {
            region = nil
        }
        guard let rate = Int(values["--fps"] ?? "60"), [30, 60].contains(rate) else {
            throw CaptureError("Frame rate must be 30 or 60.")
        }
        fps = rate
        microphone = values["--mic"]
        camera = values["--camera"]
        systemAudio = values["--system-audio"] != nil
    }

    func prepareDirectory() throws {
        let files = FileManager.default
        try files.createDirectory(at: directory, withIntermediateDirectories: true,
                                  attributes: [.posixPermissions: 0o700])
        let names = Set(try files.contentsOfDirectory(atPath: directory.path))
        if !names.isDisjoint(with: ["screen.mov", "events.json", "camera.mov", "mic.m4a", "project.json"]) {
            throw CaptureError("This folder already contains a recording. Choose a new output folder.")
        }
    }

    /// Display-relative crop to global Quartz points, including displays above/left of the main one.
    func bounds(in frame: CGRect) throws -> CGRect {
        guard let region else { return frame }
        guard CGRect(origin: .zero, size: frame.size).contains(region) else {
            throw CaptureError("The selected area extends outside this display.")
        }
        return region.offsetBy(dx: frame.minX, dy: frame.minY)
    }
}

struct FrameSize: Equatable {
    let width: Int
    let height: Int

    init(width: Int, height: Int) {
        self.width = width
        self.height = height
    }

    /// Keep Retina detail where possible. Offer the encoder even, 4K-bounded dimensions.
    init(points: CGSize, scale: Double) throws {
        guard points.width >= 2, points.height >= 2, points.width.isFinite, points.height.isFinite,
              scale.isFinite, scale > 0 else { throw CaptureError("The chosen source has no usable area.") }
        let factor = min(scale, 3840 / max(points.width, points.height), 2160 / min(points.width, points.height))
        width = max(2, Int((points.width * factor / 2).rounded()) * 2)
        height = max(2, Int((points.height * factor / 2).rounded()) * 2)
    }

    /// Account for black bars if a window changes aspect ratio while recording.
    func normalized(_ point: CGPoint, in rect: CGRect) -> CGPoint? {
        guard rect.width > 0, rect.height > 0, rect.contains(point) else { return nil }
        let w = Double(width), h = Double(height)
        let scale = min(w / rect.width, h / rect.height)
        return CGPoint(x: min(1, max(0, 0.5 + (point.x - rect.midX) * scale / w)),
                       y: min(1, max(0, 0.5 + (point.y - rect.midY) * scale / h)))
    }
}

struct CursorEvent: Codable {
    let t: Double
    let x: Double
    let y: Double
    let kind: String
}

struct CursorTrack {
    private(set) var events: [CursorEvent] = []
    private var last: CGPoint?
    private var wasDown = false

    /// Only ever store coordinates in the capture. A held button entering the crop isn't a click.
    mutating func sample(time: Double, position: CGPoint?, down: Bool) {
        guard time.isFinite, time >= 0, time >= (events.last?.t ?? 0) else { return }
        defer { last = position; wasDown = down }
        guard let point = position else {
            if let old = last {
                events.append(CursorEvent(t: time, x: old.x, y: old.y, kind: "hide"))
            } else if events.isEmpty {
                events.append(CursorEvent(t: time, x: 0, y: 0, kind: "hide"))
            }
            return
        }
        let transition = last != nil && down != wasDown
        if transition || point != last {
            let kind = transition ? (down ? "click" : "up") : "move"
            events.append(CursorEvent(t: time, x: point.x, y: point.y, kind: kind))
        }
    }
}

struct WriterPressure: Codable {
    private(set) var skippedVideoFrames = 0
    private(set) var skippedAudioBuffers = 0
    mutating func skip(video: Bool) {
        if video { skippedVideoFrames += 1 } else { skippedAudioBuffers += 1 }
    }
}

/// The legacy counters include both true screen updates and repeated or
/// closing holds. An unavailable input is not an estimate of missed capture
/// updates, and cannot select a recording FPS (or a cause) after the fact.
func writerPressureWarning(skippedVideo: Int, skippedAudio: Int) -> String? {
    guard skippedVideo > 0 || skippedAudio > 0 else { return nil }
    var skipped: [String] = []
    if skippedVideo > 0 { skipped.append("\(skippedVideo) lượt ghi hình (có thể gồm khung giữ)") }
    if skippedAudio > 0 { skipped.append("\(skippedAudio) gói âm thanh") }
    let check = skippedVideo > 0 && skippedAudio > 0
        ? "Xem và nghe lại video để kiểm tra chuyển động và âm thanh."
        : skippedVideo > 0
            ? "Xem lại video để kiểm tra chuyển động."
            : "Nghe lại video để kiểm tra âm thanh."
    return "Bộ ghi chưa sẵn sàng nên đã bỏ qua " + skipped.joined(separator: " và ") + ". " + check
}

// Opt-in screen-only aggregate diagnostics. No timestamps, media, or
// source identifiers are serialized by these types.
@inline(__always)
func incrementCaptureCount(_ value: inout UInt32) {
    if value < .max { value += 1 }
}

struct ScreenCaptureSignals: Codable {
    // Complete callbacks that already passed the existing sample, clock and
    // image guards. ScreenCaptureKit may not deliver callbacks when idle.
    private(set) var complete = UInt32(0)
    private(set) var outsideRecording = UInt32(0)
    mutating func completed() { incrementCaptureCount(&complete) }
    mutating func excluded() { incrementCaptureCount(&outsideRecording) }
}

enum ScreenPictureOrigin: Equatable {
    case source, interleaveHold, stopTail
}

struct ScreenWriterOutcomeCounts: Codable {
    fileprivate(set) var sourceWritten = UInt32(0)
    fileprivate(set) var sourcePressure = UInt32(0)
    fileprivate(set) var sourceTimestampRejected = UInt32(0)
    fileprivate(set) var sourceOvertakenByHold = UInt32(0)
    fileprivate(set) var interleaveHeldWritten = UInt32(0)
    fileprivate(set) var stopTailWritten = UInt32(0)
    fileprivate(set) var holdPressure = UInt32(0)
    fileprivate(set) var holdTimestampRejected = UInt32(0)
}

/// Observes the writer's decisions after the fact; it does not own the
/// writer clock. Stamp is CMTime in the recorder and an integer in tests.
struct ScreenWriterOutcomes<Stamp> {
    private(set) var counts = ScreenWriterOutcomeCounts()
    private var lastAcceptedSource: Stamp?
    private var previousWasHold = false

    mutating func wrote(_ origin: ScreenPictureOrigin, pts: Stamp) {
        previousWasHold = origin != .source
        switch origin {
        case .source:
            lastAcceptedSource = pts
            incrementCaptureCount(&counts.sourceWritten)
        case .interleaveHold:
            incrementCaptureCount(&counts.interleaveHeldWritten)
        case .stopTail:
            incrementCaptureCount(&counts.stopTailWritten)
        }
    }

    mutating func pressure(_ origin: ScreenPictureOrigin) {
        if origin == .source { incrementCaptureCount(&counts.sourcePressure) }
        else { incrementCaptureCount(&counts.holdPressure) }
    }

    mutating func rejectedTimestamp(_ origin: ScreenPictureOrigin, pts: Stamp,
                                    laterThan: (Stamp, Stamp) -> Bool) {
        // The caller already observed pts <= the last successful write.
        // Only a genuinely newer real frame can be overtaken by a hold.
        if origin != .source {
            incrementCaptureCount(&counts.holdTimestampRejected)
        } else if previousWasHold, let lastAcceptedSource, laterThan(pts, lastAcceptedSource) {
            incrementCaptureCount(&counts.sourceOvertakenByHold)
        } else {
            incrementCaptureCount(&counts.sourceTimestampRejected)
        }
    }
}

struct ScreenCaptureFlow: Codable {
    let signals: ScreenCaptureSignals
    let writer: ScreenWriterOutcomeCounts
}

struct CaptureMetadata: Codable {
    let width: Int
    let height: Int
    let duration: Double
    let events: [CursorEvent]
    var writerPressure: [String: WriterPressure]? = nil
    var screenFlow: ScreenCaptureFlow? = nil
}
