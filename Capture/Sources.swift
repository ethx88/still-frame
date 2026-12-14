import AVFoundation
import CoreGraphics
import CoreMedia
import CoreVideo
import Foundation
import ScreenCaptureKit

struct ScreenSource: Encodable {
    let id: UInt32
    let name: String
    let width: Int
    let height: Int
}

struct DeviceSource: Encodable {
    let id: String
    let name: String

    init(_ device: AVCaptureDevice) {
        id = device.uniqueID
        name = device.localizedName
    }
}

struct Sources: Encodable {
    let displays: [ScreenSource]
    let windows: [ScreenSource]
    let microphones: [DeviceSource]
    let cameras: [DeviceSource]

    static func isRecorder(_ app: SCRunningApplication) -> Bool {
        let host = ProcessInfo.processInfo.environment["STILLFRAME_HOST_BUNDLE_ID"] ?? "com.stillframe.studio"
        return app.processID == getpid() || app.bundleIdentifier == host ||
            app.bundleIdentifier == "com.stillframe.studio.capture"
    }

    static func isEligible(_ window: SCWindow) -> Bool {
        guard window.isOnScreen, window.windowLayer == 0,
              window.frame.width >= 2, window.frame.height >= 2,
              let owner = window.owningApplication else { return false }
        return !isRecorder(owner)
    }

    static func devices(_ type: AVMediaType) -> [AVCaptureDevice] {
        let kinds: [AVCaptureDevice.DeviceType] = type == .audio ? [.microphone, .external]
            : [.builtInWideAngleCamera, .external, .continuityCamera]
        let session = AVCaptureDevice.DiscoverySession(deviceTypes: kinds, mediaType: type, position: .unspecified)
        var devices = session.devices
        if let preferred = AVCaptureDevice.default(for: type),
           !devices.contains(where: { $0.uniqueID == preferred.uniqueID }) {
            devices.insert(preferred, at: 0)
        }
        return devices
    }

    init(content: SCShareableContent) {
        displays = content.displays.enumerated().map { index, display in
            ScreenSource(id: display.displayID, name: "Màn hình \(index + 1)",
                         width: Int(display.frame.width), height: Int(display.frame.height))
        }
        windows = content.windows.filter(Self.isEligible).map { window in
            let owner = window.owningApplication?.applicationName ?? "Cửa sổ"
            let title = window.title?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            let label = title.isEmpty || owner == title ? owner : "\(owner) · \(title)"
            return ScreenSource(id: window.windowID, name: label, width: Int(window.frame.width),
                                height: Int(window.frame.height))
        }
        microphones = Self.devices(.audio).map(DeviceSource.init)
        cameras = Self.devices(.video).map(DeviceSource.init)
    }

    @MainActor
    static func content() async throws -> SCShareableContent {
        guard CGPreflightScreenCaptureAccess() || CGRequestScreenCaptureAccess() else {
            throw CaptureError("Hãy cho phép ghi màn hình trong Cài đặt hệ thống → Quyền riêng tư & Bảo mật, rồi mở lại Stillframe.")
        }
        return try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: true)
    }

    static func authorize(_ type: AVMediaType, id: String?) async throws -> AVCaptureDevice? {
        guard let id else { return nil }
        let label = type == .video ? "camera" : "micrô"
        guard await AVCaptureDevice.requestAccess(for: type) else {
            throw CaptureError("Hãy cho phép dùng \(label) trong Cài đặt hệ thống → Quyền riêng tư & Bảo mật.")
        }
        let selected = id == "default" ? AVCaptureDevice.default(for: type)
            : devices(type).first { $0.uniqueID == id }
        guard let selected else { throw CaptureError("Không tìm thấy \(label) đã chọn.") }
        return selected
    }
}

struct CapturePlan {
    let filter: SCContentFilter
    let configuration: SCStreamConfiguration
    let size: FrameSize
    let bounds: CGRect
    let windowID: CGWindowID?

    init(_ options: Options, content: SCShareableContent, microphone: AVCaptureDevice?) throws {
        let config = SCStreamConfiguration()
        switch options.source {
        case .display(let id):
            guard let display = content.displays.first(where: { $0.displayID == id }) else {
                throw CaptureError("Màn hình đã chọn không còn kết nối.")
            }
            filter = SCContentFilter(display: display, excludingApplications: content.applications.filter(Sources.isRecorder),
                                     exceptingWindows: [])
            bounds = try options.bounds(in: display.frame)
            windowID = nil
            if let region = options.region { config.sourceRect = region }
        case .window(let id):
            guard let window = content.windows.first(where: { $0.windowID == id && Sources.isEligible($0) }) else {
                throw CaptureError("Không tìm thấy cửa sổ. Hãy chọn lại nguồn quay.")
            }
            filter = SCContentFilter(desktopIndependentWindow: window)
            bounds = window.frame
            windowID = id
            config.ignoreShadowsSingleWindow = true
        }
        size = try FrameSize(points: bounds.size, scale: Double(filter.pointPixelScale))
        config.width = size.width
        config.height = size.height
        config.scalesToFit = true
        config.preservesAspectRatio = true
        config.pixelFormat = kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange
        config.queueDepth = 5
        config.minimumFrameInterval = CMTime(value: 1, timescale: Int32(options.fps))
        config.showsCursor = false
        config.showMouseClicks = false
        config.capturesAudio = options.systemAudio
        config.excludesCurrentProcessAudio = true
        config.sampleRate = 48_000
        config.channelCount = 2
        config.captureMicrophone = microphone != nil
        if let microphone { config.microphoneCaptureDeviceID = microphone.uniqueID }
        configuration = config
    }
}

/// Sample only point/button state while recording. No keyboard hooks, event taps or input log.
final class CursorSampler {
    private let size: FrameSize
    private let windowID: CGWindowID?
    private var target: CGRect?
    private var occluders = [CGRect]()
    private var nextLookup = 0.0
    private(set) var track = CursorTrack()

    init(plan: CapturePlan) {
        size = plan.size
        windowID = plan.windowID
        target = plan.bounds
    }

    private func updateWindow(_ id: CGWindowID) {
        target = nil
        occluders.removeAll(keepingCapacity: true)
        guard let windows = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements],
                                                        kCGNullWindowID) as? [[String: Any]] else { return }
        for window in windows {
            guard let number = window[kCGWindowNumber as String] as? NSNumber,
                  let rect = window[kCGWindowBounds as String] as? [String: NSNumber],
                  let x = rect["X"], let y = rect["Y"], let w = rect["Width"], let h = rect["Height"]
            else { continue }
            let frame = CGRect(x: x.doubleValue, y: y.doubleValue, width: w.doubleValue, height: h.doubleValue)
            if number.uint32Value == id {
                target = frame
                return
            }
            if (window[kCGWindowLayer as String] as? NSNumber)?.intValue == 0,
               (window[kCGWindowAlpha as String] as? NSNumber)?.doubleValue ?? 1.0 > 0.01 {
                occluders.append(frame)
            }
        }
    }

    func sample(at time: Double) {
        if let windowID, time >= nextLookup {
            nextLookup = time + 0.1
            updateWindow(windowID)
        }
        let down = CGEventSource.buttonState(.combinedSessionState, button: .left) ||
            CGEventSource.buttonState(.combinedSessionState, button: .right)
        var position: CGPoint?
        if let point = CGEvent(source: nil)?.location, let frame = target,
           !occluders.contains(where: { $0.contains(point) }) {
            position = size.normalized(point, in: frame)
        }
        track.sample(time: time, position: position, down: down)
    }
}
