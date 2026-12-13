import Cocoa
import WebKit

final class Hub: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate, WKScriptMessageHandler {
    let worker = Process()
    let pipe = Pipe()
    let address = URL(string: "http://127.0.0.1:8787/")!
    let window = NSWindow(contentRect: NSRect(x:0,y:0,width:1140,height:840),
                          styleMask:[.titled,.closable,.resizable,.miniaturizable],backing:.buffered,defer:false)
    let web = WKWebView()
    var quitting = false

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame, let lang=message.body as? String,
              let menus=NSApp.mainMenu?.items, menus.count>=2 else {return}
        let fa=lang=="fa"
        let titles=fa ? ["باز کردن در مرورگر","نمایش فایل رمز وب","","خروج از رله‌دسک"] : ["Open in Browser","Show Web Password File","","Quit Relaydesk Hub"]
        for (item,title) in zip(menus[0].submenu?.items ?? [],titles) where !title.isEmpty {item.title=title}
        menus[1].submenu?.title=fa ? "ویرایش" : "Edit"
        let edits=fa ? ["واگرد","برش","کپی","جای‌گذاری","انتخاب همه"] : ["Undo","Cut","Copy","Paste","Select All"]
        for (item,title) in zip(menus[1].submenu?.items ?? [],edits){item.title=title}
        window.title=fa ? "رله‌دسک" : "Relaydesk Hub"
    }
    func applicationDidFinishLaunching(_ notification: Notification) {
        let menu = NSMenu()
        func submenu(_ title: String) -> NSMenu {
            let item = NSMenuItem()
            menu.addItem(item)
            let sub = NSMenu(title:title)
            item.submenu = sub
            return sub
        }
        let hub = submenu("Relaydesk Hub")
        hub.addItem(withTitle:"Open in Browser",action:#selector(browser),keyEquivalent:"b").target=self
        hub.addItem(withTitle:"Show Web Password File",action:#selector(password),keyEquivalent:"").target=self
        hub.addItem(.separator())
        hub.addItem(withTitle:"Quit Relaydesk Hub",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        let edit = submenu("Edit")
        for (title,key) in [("Undo","z"),("Cut","x"),("Copy","c"),("Paste","v"),("Select All","a")] {
            edit.addItem(withTitle:title,action:Selector(title=="Select All" ? "selectAll:" : title.lowercased()+":"),keyEquivalent:key)
        }
        NSApp.mainMenu=menu
        web.navigationDelegate=self
        web.uiDelegate=self
        web.configuration.userContentController.add(self,name:"locale")
        window.contentView=web
        window.title="Relaydesk Hub"
        window.minSize=NSSize(width:605,height:570)
        window.isReleasedWhenClosed=false
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        web.loadHTMLString("<p style='font:16px system-ui;margin:48px'>Opening your tunnel workspace…</p>",baseURL:nil)
        worker.executableURL=Bundle.main.resourceURL!.appendingPathComponent("hubserver/hubserver")
        worker.arguments=["--desktop"]
        worker.standardOutput=pipe
        worker.terminationHandler={_ in DispatchQueue.main.async {
            if self.quitting { NSApp.reply(toApplicationShouldTerminate:true); return }
            self.alert("The local server stopped. Check whether port 8787 or the workspace is already in use.")
            NSApp.terminate(nil)
        }}
        do {try worker.run()} catch {alert(error.localizedDescription);NSApp.terminate(nil);return}
        DispatchQueue.global().async {
            let bytes=self.pipe.fileHandleForReading.availableData
            guard let token=String(data:bytes,encoding:.utf8)?.trimmingCharacters(in:.whitespacesAndNewlines),token.count==43 else {return}
            DispatchQueue.main.async {
                let properties:[HTTPCookiePropertyKey:Any]=[.domain:"127.0.0.1",.path:"/",.name:"relaydesk_session",.value:token,
                        HTTPCookiePropertyKey("HttpOnly"):"TRUE",HTTPCookiePropertyKey("SameSite"):"Strict"]
                guard let cookie=HTTPCookie(properties:properties) else {return}
                self.web.configuration.websiteDataStore.httpCookieStore.setCookie(cookie) {
                    self.web.load(URLRequest(url:self.address))
                }
            }
        }
    }
    func alert(_ text:String){
        let a=NSAlert()
        a.messageText=text
        a.runModal()
    }
    @objc func browser(){ NSWorkspace.shared.open(address) }
    @objc func password(){
        let path=FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/Relaydesk Hub/operator-access.txt")
        NSWorkspace.shared.activateFileViewerSelecting([path])
    }
    func applicationShouldHandleReopen(_ sender:NSApplication,hasVisibleWindows flag:Bool)->Bool{
        window.makeKeyAndOrderFront(nil)
        return true
    }
    func applicationShouldTerminate(_ sender:NSApplication)->NSApplication.TerminateReply{
        if !worker.isRunning {return .terminateNow}
        quitting=true
        worker.terminate()
        return .terminateLater
    }
    func webView(_ webView:WKWebView,decidePolicyFor action:WKNavigationAction,decisionHandler:@escaping(WKNavigationActionPolicy)->Void){
        guard let url=action.request.url else {decisionHandler(.cancel);return}
        if url.scheme=="about" {decisionHandler(.allow);return}
        if url.scheme=="http", url.host=="127.0.0.1", url.port==8787 {
            decisionHandler(action.shouldPerformDownload ? .download : .allow)
        } else {
            if url.scheme=="https" && action.navigationType == .linkActivated {NSWorkspace.shared.open(url)}
            decisionHandler(.cancel)
        }
    }
    func webView(_ webView:WKWebView,navigationAction:WKNavigationAction,didBecome download:WKDownload){download.delegate=self}
    func webView(_ webView:WKWebView,runOpenPanelWith parameters:WKOpenPanelParameters,initiatedByFrame frame:WKFrameInfo,completionHandler:@escaping([URL]?)->Void){
        let panel=NSOpenPanel()
        panel.canChooseDirectories=false
        panel.beginSheetModal(for:window){result in completionHandler(result == .OK ? panel.urls : nil)}
    }
    func download(_ download:WKDownload,decideDestinationUsing response:URLResponse,suggestedFilename:String,completionHandler:@escaping(URL?)->Void){
        let save=NSSavePanel()
        save.nameFieldStringValue=suggestedFilename
        save.beginSheetModal(for:window){result in completionHandler(result == .OK ? save.url : nil)}
    }
    func download(_ download:WKDownload,didFailWithError error:Error,resumeData:Data?){alert(error.localizedDescription)}
}
let app=NSApplication.shared
let hub=Hub()
app.delegate=hub
app.setActivationPolicy(.regular)
app.run()
