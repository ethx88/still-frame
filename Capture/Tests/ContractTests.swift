import Foundation

@main
struct ContractTests {
    static func main() throws {
        let path = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let args = ["--output", path.path, "--display", "93"]
        let options = try Options(args + ["--region", "120,10,800,500", "--fps", "30",
                                        "--mic", "usb-1", "--camera", "default", "--system-audio"])
        precondition(options.source == .display(93) && options.fps == 30)
        precondition(options.microphone == "usb-1" && options.camera == "default" && options.systemAudio)
        let rect = try options.bounds(in: CGRect(x: -1440, y: -100, width: 1440, height: 900))
        precondition(rect == CGRect(x: -1320, y: -90, width: 800, height: 500))
        precondition((try? options.bounds(in: CGRect(x: 0, y: 0, width: 800, height: 500))) == nil)
        let window = try Options(["--window", "85", "--output", path.path])
        precondition(window.source == .window(85) && window.fps == 60 && !window.systemAudio)
        let errors: [[String]] = [[], ["--output", path.path], args + ["--window", "1"],
            args + ["--fps", "20"], args + ["--region", "1,2,nan,10"], args + ["--region", "1,2,3,,4"],
            args + ["--region", "-1,0,20,20"], args + ["--mic"], args + ["--unsupported"],
            ["--output", path.path, "--window", "4", "--region", "0,0,3,3"]]
        for bad in errors { precondition((try? Options(bad)) == nil, bad.joined(separator: " ")) }
        let size = try FrameSize(points: rect.size, scale: 2)
        precondition(size == FrameSize(width: 1600, height: 1000))
        let large = try FrameSize(points: CGSize(width: 3024, height: 1964), scale: 2)
        precondition(large.height == 2160 && large.width.isMultiple(of: 2) && large.width <= 3840)
        let landscape = FrameSize(width: 1920, height: 1080)
        let square = CGRect(x: 20, y: 10, width: 500, height: 500)
        precondition(landscape.normalized(CGPoint(x: 20, y: 10), in: square) == CGPoint(x: 0.21875, y: 0))
        precondition(size.normalized(CGPoint(x: -920, y: 160), in: rect) == CGPoint(x: 0.5, y: 0.5))
        precondition(size.normalized(CGPoint(x: 10, y: 10), in: rect) == nil)
        var track = CursorTrack()
        track.sample(time: 0, position: nil, down: true)
        track.sample(time: 0.1, position: .zero, down: true)
        track.sample(time: 0.2, position: .zero, down: false)
        track.sample(time: 0.3, position: .zero, down: false)
        track.sample(time: 0.4, position: .zero, down: true)
        track.sample(time: 0.5, position: nil, down: true)
        track.sample(time: 0.6, position: nil, down: false)
        precondition(track.events.map(\.kind) == ["hide", "move", "up", "click", "hide"])
        var pressure = WriterPressure()
        pressure.skip(video: true)
        pressure.skip(video: false)
        pressure.skip(video: true)
        let json = try JSONEncoder().encode(CaptureMetadata(width: size.width, height: size.height,
                                                             duration: 0.8, events: track.events,
                                                             writerPressure: ["screen": pressure]))
        let metadata = try JSONDecoder().decode(CaptureMetadata.self, from: json)
        precondition(metadata.events[3].t == 0.4 && metadata.width == 1600)
        precondition(metadata.writerPressure?["screen"]?.skippedVideoFrames == 2)
        precondition(metadata.writerPressure?["screen"]?.skippedAudioBuffers == 1)
        try options.prepareDirectory()
        defer { try? FileManager.default.removeItem(at: path) }
        try Data().write(to: path.appendingPathComponent("screen.mov"))
        precondition((try? options.prepareDirectory()) == nil)
        print("Capture contract passed: arguments, crop, Retina, aspect fit, cursor, JSON and overwrite protection")
    }
}
