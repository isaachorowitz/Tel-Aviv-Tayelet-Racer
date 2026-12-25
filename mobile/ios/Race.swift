import UIKit
import WebKit
import GameController

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {}

final class RaceScene: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    private let race = RaceController()

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession,
               options connectionOptions: UIScene.ConnectionOptions) {
        guard let scene = scene as? UIWindowScene else { return }
        let window = UIWindow(windowScene: scene)
        window.rootViewController = race
        self.window = window
        window.makeKeyAndVisible()
        if let url = connectionOptions.urlContexts.first?.url { race.open(url) }
    }

    func scene(_ scene: UIScene, openURLContexts contexts: Set<UIOpenURLContext>) {
        if let url = contexts.first?.url { race.open(url) }
    }

    func sceneWillResignActive(_ scene: UIScene) { race.pause() }
    func sceneDidEnterBackground(_ scene: UIScene) { race.pause() }
}

final class RaceBridge: NSObject, WKScriptMessageHandler {
    weak var controller: RaceController?

    func userContentController(_ userContentController: WKUserContentController,
                               didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame, message.frameInfo.request.url?.isFileURL == true,
              let payload = message.body as? [String: String],
              let data = payload["data"], data.utf8.count <= 4096 else { return }
        switch payload["type"] {
        case "audience": controller?.audience(data, racing: payload["state"] == "race")
        case "save": UserDefaults.standard.set(data, forKey: "driver")
        case "share": controller?.share(data)
        default: break
        }
    }
}

final class RaceController: UIViewController, WKNavigationDelegate {
    private var game: WKWebView!
    private var ready = false
    private var pending: String?
    private var pad: GCExtendedGamepad?

    @objc private func connectController() {
        pad?.valueChangedHandler = nil
        pad = GCController.controllers().compactMap(\.extendedGamepad).first
        pad?.valueChangedHandler = { [weak self] _, _ in
            DispatchQueue.main.async { self?.sendPad() }
        }
        sendPad()
    }

    private func sendPad() {
        guard ready else { return }
        guard let pad else {
            game.evaluateJavaScript("window.quickPad(0,-1)")
            return
        }
        let buttons: [(Int, GCControllerButtonInput)] = [
            (0, pad.buttonA), (1, pad.buttonB), (2, pad.buttonX),
            (5, pad.rightShoulder), (9, pad.buttonMenu), (12, pad.dpad.up),
            (13, pad.dpad.down), (14, pad.dpad.left), (15, pad.dpad.right)
        ]
        var mask = 0
        for (index, button) in buttons where button.isPressed { mask |= 1 << index }
        game.evaluateJavaScript("window.quickPad(\(pad.leftThumbstick.xAxis.value),\(mask))")
    }
    private let entry = Bundle.main.url(forResource: "index", withExtension: "html", subdirectory: "quick")!

    override var prefersStatusBarHidden: Bool { true }
    override var prefersHomeIndicatorAutoHidden: Bool { true }
    override var preferredScreenEdgesDeferringSystemGestures: UIRectEdge { [.left, .right, .bottom] }

    override func loadView() {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        let bridge = RaceBridge()
        bridge.controller = self
        config.userContentController.add(bridge, name: "quick")
        game = WKWebView(frame: .zero, configuration: config)
        game.isOpaque = false
        game.backgroundColor = UIColor(red: 0.035, green: 0.176, blue: 0.243, alpha: 1)
        game.scrollView.isScrollEnabled = false
        game.scrollView.contentInsetAdjustmentBehavior = .never
        game.navigationDelegate = self
        view = game
        for name in [Notification.Name.GCControllerDidConnect, .GCControllerDidDisconnect] {
            NotificationCenter.default.addObserver(self, selector: #selector(connectController),
                                                    name: name, object: nil)
        }
        loadGame()
    }

    private func loadGame() {
        ready = false
        let saved = UserDefaults.standard.string(forKey: "driver") ?? "{}"
        let quoted = String(decoding: try! JSONEncoder().encode(saved), as: UTF8.self)
        let scripts = game.configuration.userContentController
        scripts.removeAllUserScripts()
        scripts.addUserScript(WKUserScript(source: "window.quickSave = " + quoted,
                                           injectionTime: .atDocumentStart, forMainFrameOnly: true))
        game.loadFileURL(entry, allowingReadAccessTo: entry.deletingLastPathComponent())
    }

    func pause() {
        guard ready else { return }
        game.evaluateJavaScript("window.quickPause?.()")
    }

    func open(_ url: URL) {
        guard url.scheme == "tayelet", url.host == "quick",
              let query = URLComponents(url: url, resolvingAgainstBaseURL: false)?.percentEncodedQuery,
              query.utf8.count <= 128 else { return }
        pending = query
        deliverLink()
    }

    private func deliverLink() {
        guard ready, let query = pending else { return }
        pending = nil
        game.callAsyncJavaScript("window.quickLink(query)", arguments: ["query": query],
                                 in: nil, in: .page, completionHandler: nil)
    }

    private var nextBeat: TimeInterval = 0
    private var opened = false
    fileprivate func audience(_ nonce: String, racing: Bool) {
        guard UUID(uuidString: nonce) != nil, let scene = view.window?.windowScene,
              scene.activationState == .foregroundActive || scene.activationState == .foregroundInactive,
              ProcessInfo.processInfo.systemUptime >= nextBeat else { return }
        nextBeat = ProcessInfo.processInfo.systemUptime + 55
        let storage = UserDefaults.standard
        let id = storage.string(forKey: "audienceID") ??
            UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased()
        storage.set(id, forKey: "audienceID")
        var request = URLRequest(url: URL(string: "https://tayelet.ziplyne.agency/api/beat")!)
        request.timeoutInterval = 8
        request.httpMethod = "POST"
        request.httpShouldHandleCookies = false
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try? JSONEncoder().encode(["id":id, "os":"ios", "s":racing ? "race" : "menu",
                                                      "e":opened ? "" : "open"])
        opened = true
        Task { [weak self] in
            var value: Any = NSNull()
            if let (data, response) = try? await URLSession.shared.data(for: request),
               (response as? HTTPURLResponse)?.statusCode == 200, data.count <= 512,
               let stats = try? JSONSerialization.jsonObject(with: data) as? [String:Any] {
                value = stats.filter { ["now","players","next","capped"].contains($0.key) && $0.value is NSNumber }
            }
            self?.game.callAsyncJavaScript("window.quickAudience(nonce, data)",
                arguments: ["nonce":nonce, "data":value], in:nil, in:.page, completionHandler:nil)
        }
    }

    func share(_ message: String) {
        guard presentedViewController == nil else { return }
        let sheet = UIActivityViewController(activityItems: [message], applicationActivities: nil)
        sheet.popoverPresentationController?.sourceView = view
        sheet.popoverPresentationController?.sourceRect = CGRect(x: view.bounds.midX,
                            y: view.bounds.midY, width: 1, height: 1)
        present(sheet, animated: true)
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        ready = true
        connectController()
        deliverLink()
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { loadGame() }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { decisionHandler(.cancel); return }
        if url == entry && action.targetFrame?.isMainFrame == true {
            decisionHandler(.allow)
            return
        }
        decisionHandler(.cancel)
        if action.navigationType == .linkActivated,
           ["https://tayelet.ziplyne.agency/club/", "https://tayelet.ziplyne.agency/play/"].contains(url.absoluteString) {
            UIApplication.shared.open(url)
        }
    }
}
