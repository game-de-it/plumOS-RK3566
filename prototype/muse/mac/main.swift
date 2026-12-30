import Cocoa
import CoreBluetooth

let svc=CBUUID(string:"7fdd3d1c-38ea-46cf-8b46-314ecf5f240c")
let rxID=CBUUID(string:"4d593029-28a2-4a6e-a1f0-3c2d5e8f9b01")
let txID=CBUUID(string:"d75dc4ca-7b2b-4e9c-8f0a-1d2e3f4a5b6c")

final class App: NSObject, NSApplicationDelegate, CBPeripheralManagerDelegate {
 let win=NSWindow(contentRect:NSMakeRect(0,0,588,490),styleMask:[.titled,.closable,.miniaturizable],backing:.buffered,defer:false)
 let label=NSTextField(wrappingLabelWithString:"")
 let step=NSTextField(labelWithString:"")
 let code=NSTextField(labelWithString:"")
 let field=NSSecureTextField()
 let start=NSButton()
 let retry=NSButton()
 let match=NSButton(checkboxWithTitle:tr("match"),target:nil,action:nil)
 let conn=SetupLink()
 var pm:CBPeripheralManager!
 var name=""
 var central:CBCentral?
 var queue=[Data]()
 var last=Data()
 var char:CBMutableCharacteristic!
 var alt:Timer?
 var opening=true
 var useName=true
 var active=false
 var approved=false
 var finished=false

 func text(_ s:String, _ frame:NSRect, _ size:CGFloat=14) -> NSTextField {
   let t=NSTextField(wrappingLabelWithString:s)
   t.font = .systemFont(ofSize:size)
   t.frame=frame
   win.contentView!.addSubview(t)
   return t
 }
 func status(_ state:String,_ message:String) {
   label.stringValue=message
   if state=="discover" || state=="match" { step.stringValue=tr("verifyStep") }
   else if state=="confirmed" { step.stringValue=tr("tokenStep") }
   else if active { step.stringValue=tr("phoneStep") }
   else if finished { step.stringValue=tr("paired") }
   else { step.stringValue=tr("checkLink") }
 }
 func applicationDidFinishLaunching(_ n:Notification){
    let menu=NSMenu()
    let appMenu=NSMenu()
    appMenu.addItem(withTitle:tr("quit"),action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
    let root=NSMenuItem();menu.addItem(root);root.submenu=appMenu
    let edit=NSMenu(title:tr("edit"))
    edit.addItem(withTitle:tr("paste"),action:#selector(NSText.paste(_:)),keyEquivalent:"v")
    edit.addItem(withTitle:tr("selectAll"),action:#selector(NSText.selectAll(_:)),keyEquivalent:"a")
    let editor=NSMenuItem();menu.addItem(editor);editor.submenu=edit
    NSApp.mainMenu=menu
    win.title="Muse Setup   ·   plumOS"
    win.isReleasedWhenClosed=false
    step.frame=NSMakeRect(28,431,380,36)
    step.font = .systemFont(ofSize:23,weight:.semibold)
    label.frame=NSMakeRect(29,341,532,85)
    label.font = .systemFont(ofSize:15)
    code.frame=NSMakeRect(28,286,536,54)
    code.font = .monospacedSystemFont(ofSize:32,weight:.medium)
    code.textColor = .controlAccentColor
    match.frame=NSMakeRect(29,257,420,26)
    match.target=self;match.action = #selector(check)
    field.placeholderString=tr("tokenPlaceholder")
    field.frame=NSMakeRect(28,205,530,32)
    field.font = .systemFont(ofSize:16)
    start.title=tr("start");start.target=self;start.action=#selector(begin);start.bezelStyle = .rounded
    start.frame=NSMakeRect(407,151,156,42)
    let link=NSButton(title:tr("tokenLink"),target:self,action:#selector(visit))
    link.frame=NSMakeRect(20,151,304,42)
    retry.title=tr("retry");retry.target=self;retry.action=#selector(search);retry.bezelStyle = .rounded
    retry.frame=NSMakeRect(410,432,156,32)
    let foot=text(tr("privacy"),NSMakeRect(29,46,528,83),13)
    foot.textColor = .secondaryLabelColor
    let terms=NSButton(title:tr("terms"),target:self,action:#selector(showTerms))
    terms.frame=NSMakeRect(22,15,360,32)
    for v in [field,start,link,retry,label,step,code,match,terms] {win.contentView!.addSubview(v)}
    win.center();win.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true)
    conn.onEvent = { [weak self] s in self?.event(s) }
    conn.onLanguage = { [weak self] code in
       guard let self = self else {return}
       Strings.language = Strings.supported.contains(code) ? code : Strings.systemLanguage
       appMenu.items.first?.title=tr("quit")
       edit.title=tr("edit")
       edit.items.first?.title=tr("paste")
       edit.items.last?.title=tr("selectAll")
       self.match.title=tr("match")
       self.start.title=tr("start")
       self.retry.title=tr("retry")
       self.field.placeholderString=tr("tokenPlaceholder")
       link.title=tr("tokenLink")
       terms.title=tr("terms")
       foot.stringValue=tr("privacy")
       self.status("discover",tr("discoverMac"))
    }
    pm=CBPeripheralManager(delegate:self,queue:.main)
    search()
 }
 @objc func visit(){NSWorkspace.shared.open(URL(string:"https://gadgets.muse.ai/settings/sdk-tokens")!)}
 @objc func showTerms(){NSWorkspace.shared.open(URL(string:"https://gadgets.muse.ai/sdk-terms")!)}
 @objc func search(){
    stop()
    code.stringValue="—"
    finished=false
    conn.discover()
 }
 func peripheralManagerDidUpdateState(_ p:CBPeripheralManager) {
    if p.state != .poweredOn && active {stop()}
    check()
 }
 @objc func check() {
    let ready=approved && pm.state == .poweredOn && !active
    field.isEnabled=ready && match.state == .on
    start.isEnabled=field.isEnabled
    if approved && !active {
        status("confirmed",pm.state == .poweredOn
          ? tr("tokenGuide")
          : tr("macBluetooth"))
    } else if !finished && !active && pm.state == .unauthorized {
        status("permission",tr("macPermission"))
    }
 }
 func send(_ s:String){ if active {conn.send(s)} }
 @objc func begin(){
    let value=field.stringValue.trimmingCharacters(in:.whitespacesAndNewlines)
    guard approved, match.state == .on, !active, pm.state == .poweredOn else{return}
    guard value.range(of:"^mgst_[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048]$",options:.regularExpression) != nil else {
        status("confirmed",tr("invalidToken"));return
    }
    field.stringValue="";active=true;match.isEnabled=false;retry.isEnabled=false;check()
    status("starting",tr("starting"))
    send(value)
 }
 func event(_ s:String) {
    if s=="discover" {
        status(s,tr("discoverMac"))
    } else if s=="permission" && !active {
        status("discover",tr("localPermission"))
    } else if s.hasPrefix("code ") {
        code.stringValue=String(s.dropFirst(5))
        status("match",tr("compare"))
    } else if s=="wire confirmed" && !active {
        approved=true;match.isEnabled=true;check()
    } else if s.hasPrefix("wire ") && active {
        line(String(s.dropFirst(5)))
    } else {
        stop();status("failed",tr("disconnected"))
    }
 }
 func line(_ s:String) {
    if s.hasPrefix("open "), name.isEmpty {
      name=String(s.dropFirst(5))
      guard name.range(of:"^MuseGadget[A-Fa-f0-9]{6}$",options:.regularExpression) != nil else {
          stop();status("failed",tr("badName"));return
      }
      code.stringValue=name
      let service=CBMutableService(type:svc,primary:true)
      char=CBMutableCharacteristic(type:txID,properties:[.notify,.read],value:nil,permissions:.readable)
      service.characteristics=[CBMutableCharacteristic(type:rxID,properties:[.write,.writeWithoutResponse],value:nil,permissions:.writeable),char!]
      pm.add(service)
    } else if s.hasPrefix("tx ") {
      if let data=Data(base64Encoded:String(s.dropFirst(3))), queue.count<128 {queue.append(data);flush()}
    } else if s=="window" {
      status("advertising",tr("addMac"))
    } else if s=="drop" {reset()}
    else if s=="paired" {
      finished=true;stop();retry.isEnabled=false
      status("paired",tr("savedMac"))
    } else {
      stop();status("error",s=="offline" ? tr("checkNetwork") : tr("failed"))
    }
 }
 func reset(){central=nil;last.removeAll();queue.removeAll();send("lost")}
 func stop(){
    conn.stop();active=false;approved=false;alt?.invalidate();alt=nil;opening=true;useName=true
    if pm.state == .poweredOn {pm.stopAdvertising();pm.removeAllServices()}
    name="";reset();field.stringValue="";match.state = .off;match.isEnabled=false;retry.isEnabled=true;check()
 }
 func applicationShouldTerminateAfterLastWindowClosed(_ s:NSApplication)->Bool{return true}
 func applicationWillTerminate(_ n:Notification){stop()}
 func peripheralManager(_ p:CBPeripheralManager,didAdd service:CBService,error:Error?){
   guard active else {return}
   if error != nil {stop();status("serviceError",tr("serviceError"));return}
   p.startAdvertising([CBAdvertisementDataLocalNameKey:name])
   alt=Timer.scheduledTimer(withTimeInterval:1.5,repeats:true){[weak self] _ in
     guard let a=self, a.active, a.central==nil, a.pm.state == .poweredOn, a.pm.isAdvertising else{return}
     a.pm.stopAdvertising()
     a.useName.toggle()
     if a.useName {a.pm.startAdvertising([CBAdvertisementDataLocalNameKey:a.name])}
     else {a.pm.startAdvertising([CBAdvertisementDataServiceUUIDsKey:[svc]])}
   }
 }
 func peripheralManagerDidStartAdvertising(_ p:CBPeripheralManager,error:Error?){
    guard active else {return}
    if error != nil {stop();status("advertError",tr("advertiseError"));return}
    if opening {opening=false;send("ready")}
 }
 func peripheralManager(_ p:CBPeripheralManager,central c:CBCentral,didSubscribeTo ch:CBCharacteristic){
   guard active else {return}
    if central==nil || central==c {central=c;send("mtu "+String(c.maximumUpdateValueLength+3));flush();status("connected",tr("inApp"))}
 }
 func peripheralManager(_ p:CBPeripheralManager,central c:CBCentral,didUnsubscribeFrom ch:CBCharacteristic){if central==c {reset();status("advertising",tr("phoneLost"))}}
 func peripheralManager(_ p:CBPeripheralManager,didReceiveWrite req:[CBATTRequest]){
   guard active, let first=req.first else{return}
   if !req.allSatisfy({$0.characteristic.uuid==rxID && $0.offset==0 && $0.value != nil && (central==nil || $0.central==central)}) {p.respond(to:first,withResult:.writeNotPermitted);return}
   p.respond(to:first,withResult:.success);status("exchanging",tr("exchanging"))
   for r in req {send("rx "+r.value!.base64EncodedString())}
 }
 func peripheralManager(_ p:CBPeripheralManager,didReceiveRead r:CBATTRequest){
   guard central==r.central,r.offset<=last.count else{p.respond(to:r,withResult:.readNotPermitted);return}
   r.value=last.subdata(in:r.offset..<last.count);p.respond(to:r,withResult:.success)
 }
 func peripheralManagerIsReady(toUpdateSubscribers p:CBPeripheralManager){flush()}
 func flush(){guard let c=central else{return};while let d=queue.first {if !pm.updateValue(d,for:char,onSubscribedCentrals:[c]){return};last=d;queue.removeFirst()}}
}
let app=NSApplication.shared
let delegate=App()
app.setActivationPolicy(.regular)
app.delegate=delegate
app.run()
