// macOS launches this app rather than a shell script, preserving a stable
// app identity for user consent. The editor lives in a second AppKit window.
import AppKit
import Foundation

@main
@MainActor
final class Launcher: NSObject, NSApplicationDelegate {
    private var child: Process?
    private var pendingQuit = false
    private let errors = Pipe()

    static func main() {
        let app = NSApplication.shared
        let delegate = Launcher()
        app.delegate = delegate
        app.setActivationPolicy(.accessory)
        withExtendedLifetime(delegate) { app.run() }
    }

    private func fail(_ details: String) {
        FileHandle.standardError.write(Data((details + "\n").utf8))
        let alert = NSAlert()
        alert.alertStyle = .warning
        alert.messageText = "Không thể mở Stillframe"
        alert.informativeText = details
        alert.addButton(withTitle: "Đóng")
        NSApp.activate()
        alert.runModal()
        exit(EXIT_FAILURE)
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        guard let resources = Bundle.main.resourceURL else {
            fail("Thiếu thư mục Resources. Hãy chạy lại scripts/setup.command.")
            return
        }
        let root = resources.appendingPathComponent("Studio")
        let process = Process()
        do {
            let data = try Data(contentsOf: root.appendingPathComponent("tools.json"))
            let tools = try JSONDecoder().decode([String: String].self, from: data)
            guard let python = tools["python3"] else {
                fail("Thiếu Python. Hãy chạy lại scripts/setup.command.")
                return
            }
            process.executableURL = URL(fileURLWithPath: python)
            process.arguments = ["-I", "-B", root.appendingPathComponent("session.py").path]
            process.currentDirectoryURL = root
            process.standardInput = FileHandle.nullDevice
            process.standardError = errors
            process.terminationHandler = { [weak self] completed in
                DispatchQueue.main.async { self?.completed(status: completed.terminationStatus) }
            }
            child = process
            try process.run()
        } catch {
            fail("\(error.localizedDescription)\nHãy chạy lại scripts/setup.command.")
        }
    }

    private func completed(status: Int32) {
        child = nil
        if pendingQuit {
            NSApp.reply(toApplicationShouldTerminate: true)
            return
        }
        if status != 0 {
            let data = errors.fileHandleForReading.readDataToEndOfFile()
            let reason = String(decoding: data.prefix(1800), as: UTF8.self)
                .trimmingCharacters(in: .whitespacesAndNewlines)
            fail(reason.isEmpty ? "Phiên làm việc kết thúc sớm. Hãy kiểm tra docs/SETUP.md." : reason)
        } else {
            NSApp.terminate(nil)
        }
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard let child = child, child.isRunning else { return .terminateNow }
        pendingQuit = true
        child.terminate()
        return .terminateLater
    }
}
