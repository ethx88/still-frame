import AppKit
import AVFoundation
import CoreMedia
import CoreVideo
import Darwin
import Foundation
import ScreenCaptureKit

private func output(_ object: Any) {
    guard var data = try? JSONSerialization.data(withJSONObject: object) else { return }
    data.append(0x0A)
    try? FileHandle.standardOutput.write(contentsOf: data)
}

private func outputFailure(_ error: Error) {
    output(["status": "error", "message": error.localizedDescription])
    try? FileHandle.standardError.write(contentsOf: Data((error.localizedDescription + "\n").utf8))
}

/// Start and stop the camera off the main and sample queues.
private final class Camera {
    private let session = AVCaptureSession()
    private let queue = DispatchQueue(label: "com.stillframe.studio.capture.camera")

    init(device: AVCaptureDevice, sink: Recording) throws {
        let input = try AVCaptureDeviceInput(device: device)
        let output = AVCaptureVideoDataOutput()
        output.alwaysDiscardsLateVideoFrames = true
        output.videoSettings = [
            kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA
        ]
        output.setSampleBufferDelegate(sink, queue: sink.queue)
        session.beginConfiguration()
        defer { session.commitConfiguration() }
        guard session.canAddInput(input) else { throw CaptureError("Không mở được camera.") }
        session.addInput(input)
        if session.canSetSessionPreset(.hd1280x720) { session.sessionPreset = .hd1280x720 }
        guard session.canAddOutput(output) else { throw CaptureError("Camera không hỗ trợ định dạng yêu cầu.") }
        session.addOutput(output)
        sink.cameraSession = session
    }

    func start() async throws {
        let running: Bool = await withCheckedContinuation { continuation in
            queue.async {
                self.session.startRunning()
                continuation.resume(returning: self.session.isRunning)
            }
        }
        guard running else { throw CaptureError("Camera không khởi động được.") }
    }

    func stop() async {
        await withCheckedContinuation { (continuation: CheckedContinuation<Void, Never>) in
            queue.async {
                if self.session.isRunning { self.session.stopRunning() }
                continuation.resume()
            }
        }
    }
}

@MainActor
private final class Session: NSObject {
    private var item: NSStatusItem?
    private var waiter: CheckedContinuation<Void, Never>?
    private var requestedAt: CMTime?
    private var interrupted: DispatchSourceSignal?
    private var sink: Recording?

    @objc private func stop() {
        guard requestedAt == nil else { return }
        let end = hostTime()
        requestedAt = end
        sink?.setStopTime(end)
        item?.button?.title = "Đang lưu…"
        item?.button?.isEnabled = false
        waiter?.resume()
        waiter = nil
    }

    private func waitForStop() async {
        if requestedAt != nil { return }
        await withCheckedContinuation { waiter = $0 }
    }

    private func listen() {
        let control = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        control.button?.title = "◼ Chuẩn bị"
        control.button?.toolTip = "Stillframe: bấm để dừng ghi"
        control.button?.target = self
        control.button?.action = #selector(stop)
        item = control
        // A closed pipe (e.g. the host quitting) is always a stop request.
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            while let line = readLine() {
                if line.trimmingCharacters(in: .whitespacesAndNewlines).uppercased() == "STOP" { break }
            }
            DispatchQueue.main.async { [weak self] in self?.stop() }
        }
        signal(SIGINT, SIG_IGN)
        let signalSource = DispatchSource.makeSignalSource(signal: SIGINT, queue: .main)
        signalSource.setEventHandler { [weak self] in self?.stop() }
        signalSource.resume()
        interrupted = signalSource
    }

    private func checkCancelled() throws {
        if requestedAt != nil { throw CaptureError("Đã dừng trước khi bắt đầu ghi.") }
    }

    private func started() {
        guard requestedAt == nil else { return }
        item?.button?.attributedTitle = NSAttributedString(string: "◼ Dừng ghi",
                                                           attributes: [.foregroundColor: NSColor.systemRed])
        output(["status": "recording"])
    }

    func run(_ options: Options) async throws {
        try options.prepareDirectory()
        listen()
        defer {
            interrupted?.cancel()
            if let item { NSStatusBar.system.removeStatusItem(item) }
        }

        let content = try await Sources.content()
        try checkCancelled()
        let mic = try await Sources.authorize(.audio, id: options.microphone)
        try checkCancelled()
        let device = try await Sources.authorize(.video, id: options.camera)
        try checkCancelled()
        let plan = try CapturePlan(options, content: content, microphone: mic)
        let recorder = Recording(options, plan: plan, onStart: { [weak self] in
            DispatchQueue.main.async { [weak self] in self?.started() }
        }, onFailure: { [weak self] _ in
            DispatchQueue.main.async { [weak self] in self?.stop() }
        })
        sink = recorder
        let stream = SCStream(filter: plan.filter, configuration: plan.configuration, delegate: recorder)
        try stream.addStreamOutput(recorder, type: .screen, sampleHandlerQueue: recorder.queue)
        if options.systemAudio {
            try stream.addStreamOutput(recorder, type: .audio, sampleHandlerQueue: recorder.queue)
        }
        if mic != nil {
            try stream.addStreamOutput(recorder, type: .microphone, sampleHandlerQueue: recorder.queue)
        }
        let camera = try device.map { try Camera(device: $0, sink: recorder) }
        do {
            try await camera?.start()
            try checkCancelled()
            try await stream.startCapture()
        } catch {
            await camera?.stop()
            throw error
        }
        await waitForStop()
        // Always finalize all files after a stream error, including display disconnection.
        // The original error from the delegate is reported after the screen writer drains.
        var stopError: Error?
        do { try await stream.stopCapture() } catch { stopError = error }
        await camera?.stop()
        let result = try await recorder.finish()
        var warnings = result.warnings
        if let message = stopError?.localizedDescription, !warnings.contains(message) { warnings.append(message) }
        if !warnings.isEmpty { output(["status": "warning", "message": warnings.joined(separator: " ")]) }
        output(["status": "finished", "duration": result.duration])
    }
}

@main
struct StillframeCapture {
    @MainActor
    static func main() {
        _ = umask(0o077)
        signal(SIGPIPE, SIG_IGN)
        let app = NSApplication.shared
        app.setActivationPolicy(.accessory)
        Task { @MainActor in
            do {
                let args = Array(CommandLine.arguments.dropFirst())
                switch args.first {
                case "list" where args.count == 1:
                    let content = try await Sources.content()
                    var data = try JSONEncoder().encode(Sources(content: content))
                    data.append(0x0A)
                    try FileHandle.standardOutput.write(contentsOf: data)
                case "record":
                    let options = try Options(Array(args.dropFirst()))
                    try await Session().run(options)
                default:
                    throw CaptureError("Usage: stillframe-capture list | record --output DIR (--display ID | --window ID) [--region x,y,w,h] [--fps 30|60] [--mic ID] [--camera ID] [--system-audio]")
                }
                exit(EXIT_SUCCESS)
            } catch {
                outputFailure(error)
                exit(EXIT_FAILURE)
            }
        }
        app.run()
    }
}
