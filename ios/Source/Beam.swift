import SwiftUI
import ItsytvCore
import Speech
import AVFoundation

@main struct BeamPhone: App {
    var body: some Scene { WindowGroup { Room().preferredColorScheme(.dark) } }
}
struct Channel:Identifiable,Hashable {
    let name:String, id:String, tint:Color
    init(_ name:String,_ id:String,_ tint:Color){self.name=name;self.id=id;self.tint=tint}
}
let channels:[Channel] = [
    .init("Netflix","com.netflix.Netflix",.red),.init("YouTube","com.google.ios.youtube",.red),
    .init("Disney+","com.disney.disneyplus",.cyan),.init("Prime Video","com.amazon.aiv.AIVApp",.blue),
    .init("Hulu","com.hulu.plus",.mint),.init("HBO Max","com.hbo.hbonow",.purple),
    .init("Apple TV","com.apple.TVWatchList",.white),.init("Music","com.apple.TVMusic",.pink),
    .init("Photos","com.apple.TVPhotos",.orange),.init("Peacock","com.peacocktv.peacock",.yellow),
    .init("Settings","com.apple.TVSettings",.gray)]
let lilac=Color(red:0.79,green:0.75,blue:1)
func normal(_ s:String)->String {s.lowercased().replacingOccurrences(of:"+",with:" plus ").filter{$0.isLetter || $0.isNumber}}
@MainActor final class Mic:ObservableObject {
    @Published var active=false
    @Published var note=""
    private let engine=AVAudioEngine()
    private var speech:SFSpeechRecognitionTask?
    private var req:SFSpeechAudioBufferRecognitionRequest?
    private var stopTask:Task<Void,Never>?
    private var words=""
    private var done:((String)->Void)?
    private var attempt=UUID()
    func stop(_ use:Bool=true){
        guard active else{return}
        active=false;attempt=UUID();stopTask?.cancel();engine.stop();engine.inputNode.removeTap(onBus:0)
        req?.endAudio();speech?.cancel();speech=nil;req=nil
        try? AVAudioSession.sharedInstance().setActive(false,options:.notifyOthersOnDeactivation)
        if use && !words.isEmpty {done?(words)} else if use {note="No speech heard. Tap the mic to retry."}
        done=nil
    }
    func toggle(_ action:@escaping(String)->Void){
        if active{stop();return}
        Task {
            let auth=await withCheckedContinuation { c in SFSpeechRecognizer.requestAuthorization {c.resume(returning:$0)} }
            guard auth == .authorized, await AVAudioApplication.requestRecordPermission() else{note="Allow Microphone and Speech in Settings, or type a command.";return}
            guard !active, let recognizer=SFSpeechRecognizer(locale:Locale(identifier:"en-US")),recognizer.supportsOnDeviceRecognition else{note="On-device speech unavailable. Use the keyboard.";return}
            do {
                let s=AVAudioSession.sharedInstance()
                try s.setCategory(.record,mode:.measurement)
                try s.setActive(true)
                let r=SFSpeechAudioBufferRecognitionRequest()
                r.requiresOnDeviceRecognition=true;r.shouldReportPartialResults=true
                r.contextualStrings=channels.map(\.name)+["movie time","living room","GTA 6","Xbox","YouTube"]
                let node=engine.inputNode,fmt=node.outputFormat(forBus:0)
                guard fmt.sampleRate>0 && fmt.channelCount>0 else{try? s.setActive(false);note="Microphone unavailable.";return}
                words="";note="Listening…";active=true;done=action;req=r
                let id=UUID();attempt=id
                node.installTap(onBus:0,bufferSize:1024,format:fmt){buf,_ in r.append(buf)}
                engine.prepare();try engine.start()
                speech=recognizer.recognitionTask(with:r){result,error in
                    let text=result?.bestTranscription.formattedString
                    let final=result?.isFinal ?? false
                    Task { @MainActor in
                        guard self.active,self.attempt==id else{return}
                        if let text=text,!text.isEmpty {self.note=text;self.words=text;self.schedule(1_500_000_000)}
                        if final || error != nil{self.stop()}
                    }
                }
                schedule(9_000_000_000)
            }catch{stop(false);note="Microphone busy. Try again."}
        }
    }
    func schedule(_ delay:UInt64){
        stopTask?.cancel();stopTask=Task{try? await Task.sleep(nanoseconds:delay);if !Task.isCancelled{stop()}}
    }
}
struct Room:View {
    @Environment(\.scenePhase) var phase
    @State private var manager=AppleTVManager()
    @StateObject var mic=Mic()
    @State private var pin=""
    @State private var command=""; @State private var message=""; @State private var lastApp=""
    @State private var tab=0
    @State private var showDevices=false
    @State private var sleep=false; @State private var showHelp=false
    @State private var tick=0
    @FocusState private var editing:Bool
    @AppStorage("favorite") var favorite="com.netflix.Netflix"
    @AppStorage("recents") var recents=""
    @AppStorage("savedTitle") var savedTitle=""
    var connected:Bool{manager.connectionStatus == .connected}
    var apps:[Channel]{
        let rest=manager.installedApps.compactMap{a->Channel? in
            if channels.contains(where:{$0.id==a.bundleID}){return nil}
            return Channel(a.name,a.bundleID,.indigo)
        }
        return channels+rest
    }
    var sorted:[Channel]{
        let ids=[favorite]+recents.components(separatedBy:"|")
        return ids.enumerated().compactMap{n,id in ids.firstIndex(of:id)==n ? apps.first(where:{$0.id==id}):nil}+apps.filter{!ids.contains($0.id)}
    }
    var state:String {
        switch manager.connectionStatus{
        case .connected:return "Connected directly"
        case .connecting:return "Connecting…"
        case .pairing:return "Check HDMI 3"
        case .disconnected:return "Choose Apple TV"
        case .localNetworkDenied:return "Local Network is off"
        case .error:return "Retry connection"
        }
    }
    @AppStorage("wakeOnOpen") var wakeOnOpen=true
    @State private var woke=false
    @State private var saved=false
    var canSend:Bool {
        if connected{return true}
        guard manager.connectionStatus != .pairing,manager.connectionStatus != .localNetworkDenied,
              let id=manager.lastConnectedDeviceID else{return false}
        return KeychainStorage.load(for:id) != nil
    }
    #if DEBUG
    @State private var audioTest:SFSpeechRecognitionTask?
    @State private var testRecognizer:SFSpeechRecognizer?
    @State private var testResult=""
    func testLog(_ line:String){
        guard ProcessInfo.processInfo.environment["BEAM_AUDIO_CHECK"]=="1" else{return}
        testResult+=line+"\n"
        try? testResult.write(to:URL.documentsDirectory.appending(path:"result.txt"),atomically:true,encoding:.utf8)
    }
    func audioProbe() async {
        let wasDisabled=UIApplication.shared.isIdleTimerDisabled
        UIApplication.shared.isIdleTimerDisabled=true
        defer{UIApplication.shared.isIdleTimerDisabled=wasDisabled}
        for _ in 0..<25{
            if UIApplication.shared.applicationState == .active{break}
            try? await Task.sleep(nanoseconds:200_000_000)
        }
        guard SFSpeechRecognizer.authorizationStatus() == .authorized,
              let recognizer=SFSpeechRecognizer(locale:Locale(identifier:"en-US")),recognizer.supportsOnDeviceRecognition else{testLog("speech unavailable");return}
        testRecognizer=recognizer
        for (file,app) in [("yt","YouTube"),("net","Netflix")] {
            testLog("checking "+app)
            let req=SFSpeechURLRecognitionRequest(url:URL.documentsDirectory.appending(path:file+".aiff"))
            req.requiresOnDeviceRecognition=true;req.shouldReportPartialResults=false
            req.contextualStrings=channels.map(\.name)+["movie time","living room","GTA 6","Xbox","YouTube"]
            var heard:String?
            audioTest=recognizer.recognitionTask(with:req){result,error in
                let words=result?.bestTranscription.formattedString ?? ""
                if result?.isFinal==true || error != nil{Task{@MainActor in heard=words}}
            }
            for _ in 0..<36{if heard != nil{break};try? await Task.sleep(nanoseconds:250_000_000)}
            audioTest?.cancel()
            let q=heard ?? ""
            testLog("speech target="+String(normal(q).contains(normal(app)))+" topic="+String(normal(q).contains("gta6") || normal(q).contains("gtasix")))
            guard UIApplication.shared.applicationState == .active else{testLog("phone inactive");return}
            let valid=normal(q).contains(normal(app)) && (normal(q).contains("gta6") || normal(q).contains("gtasix"))
            if !valid{testLog("using typed fallback")}
            route(valid ? q:(app=="Netflix" ? "GTA 6 in Netflix":"Open GTA 6 videos on YouTube"))
            for _ in 0..<56{
                try? await Task.sleep(nanoseconds:250_000_000)
                if message.hasPrefix("On TV") || UIApplication.shared.applicationState != .active{break}
            }
            testLog("routed="+String(lastApp==app)+" verified="+String(message.hasPrefix("On TV")))
            searchJob?.cancel();searchID=UUID()
            if !message.hasPrefix("On TV"){message=app+" search field unavailable."}
        }
        testLog("finished")
    }
    #else
    func testLog(_ line:String){}
    #endif
    func report(_ status:String){
        guard ProcessInfo.processInfo.environment["BEAM_CHECK"]=="1" else{return}
        let file=URL.documentsDirectory.appending(path:"check.txt")
        try? status.write(to:file,atomically:true,encoding:.utf8)
    }
    @AppStorage("viewerChoice") var viewerChoice="Auto"
    @State private var requestedViewer=""
    @State private var profileStatus=""
    var viewer:String{
        if viewerChoice != "Auto"{return viewerChoice}
        switch AppleTVManager.phoneModel{
        case "iPhone17,1":return "Ravi Kumar"
        case "iPhone16,1":return "Sam Singh"
        default:return "Manual"
        }
    }
    @State private var viewerReadyAt=Date.distantPast
    @State private var switchingViewer=false
    @State private var selectionToken=UUID()
    func chooseViewer(){
        let name=viewer
        guard name != "Manual",connected,requestedViewer != name,
              ["Living Room","Living Room (2)"].contains(manager.connectedDeviceName ?? "") else{return}
        let token=UUID()
        selectionToken=token;switchingViewer=true
        requestedViewer=name;profileStatus="Selecting "+name
        Task{@MainActor in
            try? await Task.sleep(nanoseconds:450_000_000)
            guard selectionToken==token,connected,requestedViewer==name,UIApplication.shared.applicationState != .background else{return}
            manager.chooseTVUser(name){success in
                DispatchQueue.main.async{
                    guard selectionToken==token,requestedViewer==name else{return}
                    switchingViewer=false
                    viewerReadyAt=Date().addingTimeInterval(success ? 2.5:0)
                    profileStatus=success ? "Apple TV · "+name:"Profile unavailable. Use the remote."
                    if ProcessInfo.processInfo.environment["BEAM_PROFILE_TEST"]=="1"{report("profile accepted=\(success) ravi=\(name == "Ravi Kumar") saved=\(saved)")}
                }
            }
            try? await Task.sleep(nanoseconds:5_000_000_000)
            if selectionToken==token && profileStatus=="Selecting "+name{switchingViewer=false;profileStatus="Profile switch unconfirmed"}
        }
    }
    func ready(){
        saved=manager.connectedDeviceID.map{KeychainStorage.load(for:$0) != nil} ?? false
        #if DEBUG
        if !checked && ProcessInfo.processInfo.environment["BEAM_AUDIO_CHECK"]=="1"{
            checked=true
            Task{@MainActor in testLog("connected");try? await Task.sleep(nanoseconds:1_500_000_000);await audioProbe()}
        }
        #endif
        if !checked && ProcessInfo.processInfo.environment["BEAM_REPLACE_TEST"]=="1"{
            checked=true
            Task{@MainActor in
                for title in ["GTA 6","Xbox"]{
                    try? await Task.sleep(nanoseconds:1_000_000_000)
                    route(title)
                    for _ in 0..<45 {
                        try? await Task.sleep(nanoseconds:250_000_000)
                        if message=="On TV · "+title{break}
                    }
                    guard message=="On TV · "+title else{report("replacement unconfirmed");return}
                }
                route("Clear search")
                try? await Task.sleep(nanoseconds:1_000_000_000)
                manager.checkSearch("",submit:false,valid:{true}){ready,match in
                    report("two queries verified, cleared=\(ready && match)")
                }
            }
        }
        if !checked && ProcessInfo.processInfo.environment["BEAM_SEARCH_TEST"]=="1"{
            checked=true
            Task{@MainActor in try? await Task.sleep(nanoseconds:1_500_000_000);route("GTA 6")}
        }
        if !checked && ProcessInfo.processInfo.environment["BEAM_YT_TEST"]=="1"{
            checked=true
            Task{@MainActor in try? await Task.sleep(nanoseconds:1_500_000_000);route("Open GTA 6 videos on YouTube")}
        }
        if !saved{message="Connected, but pairing couldn’t be saved."}
        if wakeOnOpen && !woke{woke=true;manager.pressButton(.wake)}
        chooseViewer()
        report("connected saved=\(saved) wake=\(woke) apps=\(manager.installedApps.count)")
    }
    @State private var profileApp:Channel?
    @State private var scanApp:Channel?
    @State private var cameraError=false
    @State private var profileJob:Task<Void,Never>?
    @AppStorage("profileSlots") private var slots:Data=Data()
    func slot(_ app:Channel)->Int{
        guard viewer != "Manual" else{return 0}
        let map=try? JSONDecoder().decode([String:Int].self,from:slots)
        return map?[viewer+app.id] ?? (app.name=="Netflix" ? (viewer=="Ravi Kumar" ? -2:-1):0)
    }
    func remember(_ app:Channel,_ n:Int){
        var map=(try? JSONDecoder().decode([String:Int].self,from:slots)) ?? [:]
        map[viewer+app.id]=n
        if let data=try? JSONEncoder().encode(map){slots=data}
    }
    func positionName(_ n:Int)->String{n==0 ? "Manual":(n<0 ? "Row ":"Column ")+String(abs(n))}
    func pick(_ app:Channel){
        guard connected,viewer != "Manual" else{message="Use the direction pad for manual selection.";return}
        let n=slot(app)
        guard n != 0 else{profileApp=app;return}
        profileJob?.cancel()
        message="Selecting "+viewer+" in "+app.name
        profileJob=Task{@MainActor in
            let keys=[CompanionButton](repeating:n<0 ? .up:.left,count:5)+[CompanionButton](repeating:n<0 ? .down:.right,count:abs(n)-1)+[.select]
            for key in keys{
                guard !Task.isCancelled,connected,UIApplication.shared.applicationState == .active else{return}
                manager.pressButton(key)
                try? await Task.sleep(nanoseconds:220_000_000)
            }
            if !Task.isCancelled{message="Profile keys sent · "+app.name}
        }
    }
    func profileSettings(_ app:Channel)->some View{
        NavigationStack{
            List{
                Section(viewer){
                    Text("Use only on the profile picker. Beam moves from the top or left edge, then presses OK. Check the order if profiles change.")
                    Picker("Position",selection:Binding(get:{slot(app)},set:{remember(app,$0)})){
                        ForEach(app.name=="Netflix" ? [0,-1,-2]:[0,1,2,3,4,5,6,-1,-2,-3,-4,-5,-6],id:\.self){n in Text(positionName(n)).tag(n)}
                    }
                    Button("Choose my profile now"){profileApp=nil;pick(app)}.disabled(slot(app)==0 || !connected)
                }
                Section("Two adult profiles"){
                    Text("With Ravi and Sam first on screen, hold the phone upright and frame both names. Only names and their order are checked, locally. No photo is saved.")
                    Button("Read names with camera"){cameraError=false;scanApp=app}
                }
            }.navigationTitle(app.name).toolbar{Button("Done"){profileApp=nil}}
            .sheet(item:$scanApp){a in
                VStack{
                    Text("Frame the two profile names").font(.headline)
                    if cameraError{Text("Camera unavailable. Choose the position manually.")}
                    else{ReadProfiles(name:viewer,found:{n in
                        remember(a,n);scanApp=nil
                    },failed:{cameraError=true})}
                    Button("Cancel"){scanApp=nil}.buttonStyle(.bordered)
                }.padding()
            }
        }
    }

    func press(_ b:CompanionButton){
        profileJob?.cancel()
        if b == .home || b == .sleep{lastApp=""}
        if b == .home || b == .sleep || b == .menu{searchJob?.cancel();searchID=UUID()}
        guard canSend else{showDevices=true;return}
        tick+=1;manager.pressButton(b);message="";editing=false
    }
    func clearThen(_ next:@escaping (Bool)->Void){
        let id=UUID();searchID=id
        let finish:(Bool)->Void={ok in
            guard searchID==id else{return}
            searchID=UUID();next(ok)
        }
        manager.clearRecentSearch(valid:{searchID==id}){ok in DispatchQueue.main.async{finish(ok)}}
        DispatchQueue.main.asyncAfter(deadline:.now()+0.55){finish(false)}
    }
    func launch(_ a:Channel){
        profileJob?.cancel()
        guard canSend else{showDevices=true;return}
        searchJob?.cancel();searchID=UUID()
        if manager.hasRecentSearch{clearThen{_ in manager.launchApp(bundleID:a.id)}}
        else{manager.launchApp(bundleID:a.id)}
        command="";mic.note="";message="Opening "+a.name;tick+=1;lastApp=a.name
        recents=([a.id]+recents.components(separatedBy:"|").filter{!$0.isEmpty && $0 != a.id}.prefix(4)).joined(separator:"|")
        tab=0;editing=false
    }
    @State private var searchID=UUID()
    func tvSearch(_ query:String,active:Bool=false,service:Channel?=nil){
        guard !query.isEmpty else{return}
        let label=service?.name ?? "Apple TV"
        tab=0
        let id=UUID();searchID=id;editing=false
        message="Searching "+label+" · "+query
        searchJob=Task{@MainActor in
            for _ in 0..<15{
                if connected && (active || service != nil || apps.contains(where:{normal($0.name)=="search"})){break}
                try? await Task.sleep(nanoseconds:200_000_000)
                guard !Task.isCancelled else{return}
            }
            guard connected else{message="Reconnect Apple TV to search.";command=query;return}
            chooseViewer()
            for _ in 0..<85 {
                guard !Task.isCancelled,searchID==id else{return}
                if !switchingViewer && Date()>=viewerReadyAt{break}
                try? await Task.sleep(nanoseconds:100_000_000)
            }
            guard connected,!Task.isCancelled,searchID==id else{return}
            if let service{
                lastApp=service.name
                manager.requestSearchApp(service.id){ok in
                    DispatchQueue.main.async{
                        guard searchID==id else{return}
                        testLog("launch accepted="+String(ok))
                        if !ok{searchID=UUID();message="Couldn’t open "+label;command=query}
                    }
                }
                try? await Task.sleep(nanoseconds:2_500_000_000)
                guard !Task.isCancelled,searchID==id else{return}
                if !manager.keyboardFocused{
                    manager.pressDown(.siri)
                    try? await Task.sleep(nanoseconds:65_000_000)
                    manager.release(.siri)
                    try? await Task.sleep(nanoseconds:700_000_000)
                }
            }else if !active{
                lastApp=""
                guard let app=apps.first(where:{normal($0.name)=="search"}) else{message="Apple TV Search unavailable";command=query;return}
                manager.launchApp(bundleID:app.id)
                try? await Task.sleep(nanoseconds:1_300_000_000)
            }
            var submitted=false
            for attempt in 0..<(service == nil ? 14:48){
                guard !Task.isCancelled,searchID==id else{return}
                if attempt==8 && service == nil && !active && !submitted,
                   let search=apps.first(where:{normal($0.name)=="search"}){
                    manager.launchApp(bundleID:search.id)
                }
                if attempt==5 && service != nil && !submitted{
                    message="Choose Search in "+label+" for “"+query+"”."
                    report("app search field unavailable")
                }
                manager.checkSearch(query,submit:!submitted,valid:{searchID==id}){ready,match in
                    DispatchQueue.main.async{
                        guard searchID==id,ready else{return}
                        if !submitted{testLog("field detected")}
                        submitted=true
                        if match{
                            searchID=UUID();message="On TV · "+query;report("search text verified");tick+=1
                        }
                    }
                }
                try? await Task.sleep(nanoseconds:550_000_000)
            }
            guard !Task.isCancelled,searchID==id else{return}
            searchID=UUID();message=submitted ? "Sent to TV · "+query:label+" search field unavailable."
            if !submitted{command=query}
            report("field active=\(submitted) unconfirmed")
        }
    }
    @State private var searchJob:Task<Void,Never>?
    @State private var checked=false
    func route(_ raw:String){
        profileJob?.cancel()
        let q=raw.trimmingCharacters(in:.whitespacesAndNewlines)
        guard !q.isEmpty else{return}
        guard canSend else{showDevices=true;return}
        searchJob?.cancel();searchID=UUID()
        mic.note=""
        if let url=URL(string:q),url.scheme=="https",let h=url.host?.lowercased(),["youtube.com","www.youtube.com","youtu.be","www.netflix.com","netflix.com","tv.apple.com","www.disneyplus.com","www.primevideo.com","www.hulu.com"].contains(h),url.user==nil,url.port==nil{
            manager.launchApp(bundleID:q);message="Title link sent";command="";editing=false;return
        }
        let k=normal(q)
        command="";editing=false;message=""
        let keys:[String:CompanionButton]=["back":.menu,"goback":.menu,"home":.home,"gohome":.home,"wake":.wake,"wakeup":.wake,"turnonthetv":.wake,"ok":.select,"select":.select,"up":.up,"left":.left,"down":.down,"right":.right,"louder":.volumeUp,"quieter":.volumeDown,"volumeup":.volumeUp,"volumedown":.volumeDown,"playpause":.playPause,"screensaver":.screensaver]
        if ["clearsearch","clearmylastsearch","clearthesearch","cleartext","clearthissearch","clearprevioussearch","clearlastsearch"].contains(k){
            clearThen{ok in message=ok ? "Search cleared":"No matching search is active."}
            return
        }
        if ["myprofile","choosemyprofile","selectmyprofile","usemyprofile"].contains(k){
            if let app=apps.first(where:{$0.name==lastApp}){pick(app)}else{message="Choose the app under Quick actions → App profiles."}
            return
        }
        if let key=keys[k]{press(key);return}
        if ["sleep","turnoffthetv","goodnight"].contains(k){sleep=true;return}
        if k=="movietime" || k=="movienight"{movie();return}
        if ["pause","play","resume"].contains(k){
            if manager.mrpManager.isConnected{manager.mrpManager.sendCommand(k=="pause" ? .pause:.play)}
            else{press(.playPause);message="Sent Play / Pause"}
            return
        }
        if q.lowercased().hasPrefix("type "){tvSearch(String(q.dropFirst(4)).trimmingCharacters(in:.whitespaces),active:manager.keyboardFocused);return}
        let clean=q.replacingOccurrences(of:"^(please )?(open|launch|play|watch|put on) ",with:"",options:[.caseInsensitive,.regularExpression])
        let alias=["disney":"disneyplus","prime":"primevideo","amazonprimevideo":"primevideo","max":"hbomax","tv":"appletv","applemusic":"music"]
        let name=alias[normal(clean)] ?? normal(clean)
        if let a=apps.first(where:{normal($0.name)==name}){launch(a);return}
        let target=clean.trimmingCharacters(in:.punctuationCharacters.union(.whitespaces))
        let title=target.replacingOccurrences(of:"^(show me|search for|search|find me|find|look up) ",with:"",options:[.caseInsensitive,.regularExpression])
        for split in [" on "," in "," from "," using "]{
            if let range=title.range(of:split,options:[.backwards,.caseInsensitive]){
                let service=normal(String(title[range.upperBound...]))
                if let app=apps.first(where:{normal($0.name)==(alias[service] ?? service)}){
                    let subject=String(title[..<range.lowerBound]).replacingOccurrences(of:#"\bg\s*t\s*a\s*(six|6)\b"#,with:"GTA 6",options:[.regularExpression,.caseInsensitive])
                    tvSearch(app.name=="YouTube" ? VideoQuery.query(q) ?? subject:subject,service:app)
                    return
                }
            }
        }
        if let query=VideoQuery.query(q),k.contains("youtube") || k.contains("video") || k.hasPrefix("showme"){tvSearch(query,service:channels[1]);return}
        for app in apps where title.lowercased().hasPrefix(app.name.lowercased()+" "){
            let subject=String(title.dropFirst(app.name.count+1)).replacingOccurrences(of:"^(search for|search|for) ",with:"",options:[.caseInsensitive,.regularExpression])
            tvSearch(subject,service:app);return
        }
        tvSearch(title)
    }
    func movie(){
        press(.wake);message="Movie time"
        Task{@MainActor in try? await Task.sleep(nanoseconds:1_200_000_000);if canSend,let a=apps.first(where:{$0.id==favorite}){launch(a)}}
    }
    func connect(){
        if connected{manager.checkConnection();ready();return}
        guard manager.connectionStatus != .connecting && manager.connectionStatus != .pairing else{return}
        manager.startScanning()
        if !manager.connectToLastConnectedDevice(){showDevices=true}
    }
    var body:some View{
        ZStack{
            LinearGradient(colors:[Color(red:0.16,green:0.14,blue:0.26),Color(red:0.05,green:0.05,blue:0.08)],startPoint:.topLeading,endPoint:.center).ignoresSafeArea()
            VStack(spacing:13){
                HStack{
                    Button{showDevices=true}label:{
                        VStack(alignment:.leading,spacing:3){
                            HStack{Text(manager.connectedDeviceName ?? "Living Room").font(.title2.bold());Image(systemName:"chevron.down").font(.caption)}
                            HStack{Circle().fill(connected ? Color.mint:.orange).frame(width:7,height:7);Text(state).font(.caption).foregroundStyle(.secondary)}
                        }
                    }.buttonStyle(.plain)
                    Spacer()
                    round("questionmark","Help"){showHelp=true}
                    round("power","Power"){sleep=true}
                }
                Picker("Section",selection:$tab){Text("Remote").tag(0);Text("Apps").tag(1);Text("Quick actions").tag(2)}.pickerStyle(.segmented)
                HStack(spacing:10){
                    TextField("Search TV or ask for a video",text:$command).focused($editing).autocorrectionDisabled().submitLabel(.search).onSubmit{route(command)}.padding(.leading,14)
                    if !command.isEmpty {Button("Go"){route(command)}.buttonStyle(.borderedProminent)}
                    round(mic.active ? "stop.fill":"mic.fill","Speak"){if !mic.active{message="";command="";searchJob?.cancel();searchID=UUID()};mic.toggle{route($0)}}
                }.padding(5).background(.white.opacity(0.075),in:RoundedRectangle(cornerRadius:22))
                if !message.isEmpty || mic.active || !mic.note.isEmpty {
                    Text(mic.active || message.isEmpty ? mic.note:message).font(.footnote).foregroundStyle(lilac).lineLimit(2)
                }
                if tab==0,viewer != "Manual",let app=apps.first(where:{$0.name==lastApp}),!["Settings","Search","Photos","Music","Apple TV"].contains(lastApp){
                    Button{pick(app)}label:{Label(slot(app)==0 ? "Set "+lastApp+" profile":"Choose "+viewer+" in "+lastApp,systemImage:"person.crop.circle").font(.subheadline.bold()).frame(maxWidth:.infinity,minHeight:34)}.buttonStyle(.bordered)
                }
                if tab==0{remote}else if tab==1{launcher}else{actions}
            }.padding(.horizontal,18).padding(.vertical,8)
        }.tint(lilac).sensoryFeedback(.selection,trigger:tick)
        .onAppear{report("starting");connect()}
        .onChange(of:manager.installedApps.count){_,n in if connected && !checked && ProcessInfo.processInfo.environment["BEAM_PROFILE_TEST"] != "1"{report("connected saved=\(saved) wake=\(woke) apps=\(n)")}}
        .onChange(of:phase){_,p in if p == .active{connect()}else{if p == .background{profileJob?.cancel();selectionToken=UUID();switchingViewer=false;requestedViewer="";woke=false;searchJob?.cancel();searchID=UUID()};mic.stop(false)}}
        .onChange(of:manager.connectionStatus){_,s in
            if s == .connected{showDevices=false;pin="";manager.stopScanning();message="";ready()}
            else if s == .pairing{report("needs pairing");pin="";showDevices=true}
            else if case .error = s {report("connection error");showDevices=true;manager.startScanning()}
        }
        .sheet(isPresented:$showDevices){devices}
        .sheet(item:$profileApp){app in profileSettings(app)}
        .sheet(isPresented:$showHelp){help}
        .confirmationDialog("Apple TV power",isPresented:$sleep,titleVisibility:.visible){Button("Wake"){press(.wake)};Button("Sleep",role:.destructive){press(.sleep)}}
    }
    func round(_ icon:String,_ label:String,_ block:@escaping()->Void)->some View{
        Button(action:block){Image(systemName:icon).font(.system(size:19,weight:.semibold)).frame(width:44,height:44).background(.white.opacity(0.1),in:Circle())}.buttonStyle(.plain).accessibilityLabel(label)
    }
    func key(_ icon:String,_ label:String,_ b:CompanionButton)->some View{
        Button{press(b)}label:{Image(systemName:icon).font(.title3.weight(.semibold)).frame(maxWidth:.infinity,minHeight:48).background(.white.opacity(0.1),in:RoundedRectangle(cornerRadius:17))}.buttonStyle(.plain).accessibilityLabel(label)
    }
    var remote:some View{
        VStack(spacing:10){
            if let title=manager.mrpManager.nowPlaying?.title,!title.isEmpty{
                Label(title,systemImage:"waveform").font(.subheadline).lineLimit(1)
            }
            GeometryReader{g in
                ZStack{
                    RoundedRectangle(cornerRadius:34).fill(LinearGradient(colors:[Color(red:0.29,green:0.27,blue:0.4),Color(red:0.16,green:0.16,blue:0.23)],startPoint:.topLeading,endPoint:.bottomTrailing))
                    VStack{Image(systemName:"chevron.up");Spacer();Image(systemName:"chevron.down")}.padding(18)
                    HStack{Image(systemName:"chevron.left");Spacer();Image(systemName:"chevron.right")}.padding(18)
                    Text("OK").font(.headline).foregroundStyle(.black).frame(width:70,height:70).background(lilac,in:Circle())
                }.contentShape(Rectangle()).gesture(DragGesture(minimumDistance:0).onEnded{e in
                    let dx=e.translation.width,dy=e.translation.height
                    if max(abs(dx),abs(dy))>20 {press(abs(dx)>abs(dy) ? (dx>0 ? .right:.left):(dy>0 ? .down:.up))}
                    else {
                        let x=e.location.x/max(1,g.size.width)-0.5,y=e.location.y/max(1,g.size.height)-0.5
                        if max(abs(x),abs(y))<0.24{press(.select)}
                        else{press(abs(x)>abs(y) ? (x>0 ? .right:.left):(y>0 ? .down:.up))}
                    }
                }).accessibilityElement().accessibilityLabel("Direction pad").accessibilityAction{press(.select)}
                .accessibilityAction(named:"Up"){press(.up)}.accessibilityAction(named:"Down"){press(.down)}
                .accessibilityAction(named:"Left"){press(.left)}.accessibilityAction(named:"Right"){press(.right)}
            }.frame(minHeight:116)
            HStack{key("chevron.backward","Back",.menu);key("house","Home",.home);key("playpause.fill","Play or pause",.playPause)}
            HStack{key("speaker.minus.fill","Volume down",.volumeDown);Button{launch(channels.last!)}label:{Label("Settings",systemImage:"gearshape").font(.subheadline.bold()).frame(minWidth:106,minHeight:48)};key("speaker.plus.fill","Volume up",.volumeUp)}
            ScrollView(.horizontal,showsIndicators:false){HStack{ForEach(sorted.prefix(7)){a in tile(a,small:true)}}}.frame(height:49)
        }
    }
    func tile(_ a:Channel,small:Bool=false)->some View{
        Button{launch(a)}label:{
            HStack(spacing:5){if a.id==favorite{Image(systemName:"star.fill").font(.caption)};Text(a.name).font(.subheadline.bold()).lineLimit(2)}
            .padding(.horizontal,12).frame(maxWidth:small ? nil:.infinity,minHeight:small ? 46:78)
            .background(a.tint.opacity(0.18),in:RoundedRectangle(cornerRadius:17))
        }.buttonStyle(.plain).contextMenu{Button("Use for Movie Time"){favorite=a.id}}
    }
    var launcher:some View {
        ScrollView{
            VStack(alignment:.leading){Text("Hold an app to use it for Movie Time.").font(.footnote).foregroundStyle(.secondary)
                LazyVGrid(columns:[GridItem(.flexible()),GridItem(.flexible())],spacing:12){ForEach(sorted){a in tile(a)}}
            }
        }
    }
    var actions:some View {
        ScrollView{
            VStack(alignment:.leading,spacing:15){
                Button{movie()}label:{Label("Movie Time · "+(apps.first{$0.id==favorite}?.name ?? "Netflix"),systemImage:"moon.stars.fill").frame(maxWidth:.infinity,minHeight:51)}.buttonStyle(.borderedProminent)
                HStack{key("sun.max","Wake",.wake);key("photo.on.rectangle","Screen saver",.screensaver);key("moon","Sleep",.sleep)}
                Picker("Apple TV profile",selection:$viewerChoice){
                    Text("This phone").tag("Auto")
                    Text("Ravi").tag("Ravi Kumar")
                    Text("Sam").tag("Sam Singh")
                    Text("Manual").tag("Manual")
                }.onChange(of:viewerChoice){_,_ in selectionToken=UUID();switchingViewer=false;requestedViewer="";profileStatus="";chooseViewer()}
                Text(viewer=="Manual" ? "Use the remote to pick a profile.":profileStatus.isEmpty ? viewer:profileStatus).font(.footnote)
                if viewer != "Manual"{
                    Menu("App profiles"){
                        ForEach(apps){a in Button(a.name+" · "+positionName(slot(a))){profileApp=a}}
                    }.buttonStyle(.bordered)
                }
                Toggle("Wake Apple TV when Beam opens",isOn:$wakeOnOpen)
                if connected{Label(saved ? "Pairing saved on this iPhone" : "Pairing not saved",systemImage:saved ? "checkmark.shield":"exclamationmark.triangle").font(.footnote)}
                Text("Saved title").font(.headline)
                TextField("Paste a YouTube or streaming link",text:$savedTitle).autocorrectionDisabled().textInputAutocapitalization(.never).textFieldStyle(.roundedBorder)
                Button("Open saved title"){route(savedTitle)}.disabled(savedTitle.isEmpty).buttonStyle(.bordered)
                Text("On this phone").font(.headline)
                Text("Use the mic for “Movie time”, “Go home”, “Open Disney Plus” or “Play Dune on Netflix”. Say “GTA 6 on YouTube” or “Dune in Netflix”. If an app asks for a profile, choose it and go to Search. Beam checks for the text field for 30 seconds. Plain titles go to Apple TV Search.").font(.subheadline).foregroundStyle(.secondary)
                Button("Open Apple TV Photos"){launch(channels[8])}
            }.frame(maxWidth:.infinity,alignment:.leading)
        }
    }
    var devices:some View{
        NavigationStack{
            List{
                if manager.connectionStatus == .pairing {
                    Section("Enter the TV code here"){
                        Text("Look at HDMI 3. If the screen is asleep, wake it first. If you see profiles or a screensaver, request a new code below.").font(.subheadline)
                        TextField("4 digits",text:$pin).keyboardType(.numberPad).onChange(of:pin){_,v in pin=String(v.filter{$0.isNumber}.prefix(4))}
                        Button("Pair"){manager.submitPIN(pin);pin=""}.disabled(pin.count != 4)
                        Button("Request new code"){
                            pin=""
                            manager.disconnect()
                            if !manager.connectToLastConnectedDevice(){manager.refreshScanning()}
                        }
                        Button("Choose another Apple TV"){pin="";manager.disconnect();manager.refreshScanning()}
                    }
                }else if manager.connectionStatus == .localNetworkDenied{
                    Button("Allow Local Network in Settings"){UIApplication.shared.open(URL(string:UIApplication.openSettingsURLString)!)}
                }else{
                    Section(state){
                        if case .error(let err)=manager.connectionStatus{Text(err).foregroundStyle(.orange)}
                        if manager.connectionStatus == .connecting {ProgressView()}
                        ForEach(manager.discoveredDevices){d in Button(d.name){manager.connect(to:d)}}
                        if manager.discoveredDevices.isEmpty{Text("Join the same Wi-Fi as Apple TV and allow Local Network access.").foregroundStyle(.secondary)}
                        Button("Find Apple TVs"){manager.refreshScanning()}
                        if manager.lastConnectedDeviceID != nil{Button("Reconnect"){manager.connectToLastConnectedDevice()}}
                    }
                }
            }.navigationTitle("Apple TV").toolbar{Button("Done"){showDevices=false}}
        }.onAppear{manager.startScanning()}.onDisappear{manager.stopScanning();if manager.connectionStatus == .pairing {manager.disconnect();pin=""}}
    }
    var help:some View{
        NavigationStack{List{
            Section("Connect once"){Text("Select Living Room (2) and enter the code from HDMI 3 on this phone. Beam uses your home Wi-Fi and saves the pairing in Keychain. No Mac is needed for direct controls.")}
            Section("Voice"){Text("Tap the mic and say an app name, Movie time, Home, Back, Louder or Quieter. Speech recognition requires the on-device English model. The keyboard works without microphone access.")}
            Section("Playback"){Text("Swipe the pad or tap its edges. Select OK in the middle. Apple TV and each service decide how links open. Volume and TV power depend on your audio and HDMI configuration.")}
            Section("Your photos"){Text("Apple TV Photos uses your Apple library. The separate Beam wedding gallery needs the Mac and its external drive.")}
            Section("Software"){Text("Apple TV communication uses ItsytvCore by Nick Ustinov. Open-source notices are included in the app bundle.")}
        }.navigationTitle("Using Beam").toolbar{Button("Done"){showHelp=false}}}
    }
}

import Foundation
enum VideoQuery {
    static func query(_ input:String)->String? {
        var q=input.trimmingCharacters(in:.whitespacesAndNewlines.union(.punctuationCharacters))
        func strip(_ pattern:String){
            q=q.replacingOccurrences(of:pattern,with:"",options:[.caseInsensitive,.regularExpression]).trimmingCharacters(in:.whitespaces)
        }
        strip(#"^(?:hey beam |please )+"#)
        let implicit=q.range(of:#"^(?:show me|find me|search for|look up) |\bvideos?\b"#,options:[.caseInsensitive,.regularExpression]) != nil
        strip(#"^(?:(?:open|launch|play|watch|show me|find me|find|put on|search for|search|look up|i want to watch)\s+)+"#)
        let before=q
        strip(#"\s+(?:(?:on|in|from|using)\s+)?you\s*tube(?:\s+please)?$"#)
        strip(#"^you\s*tube\s+(?:(?:and |for |search for |search |play |show me )+)?"#)
        guard before != q || implicit else{return nil}
        strip(#"^(?:videos? (?:of|about|on|for) |the (?=latest ))"#)
        strip(#"\s+videos?$"#)
        return q.isEmpty ? nil:q.replacingOccurrences(of:#"\bg\s*t\s*a\s*(six|6)\b"#,with:"GTA 6",options:[.regularExpression,.caseInsensitive])
    }
}

import Vision
import UIKit

enum Household {
    static func owner(_ text:String)->String?{
        let key=normal(text)
        if ["ravi","ravikumar","ravikumarsingh"].contains(key){return "Ravi Kumar"}
        if ["sam","samsingh"].contains(key){return "Sam Singh"}
        return nil
    }
    // Positive positions run across, negative positions down. Zero is manual.
    static func position(_ labels:[(String,CGRect)],name:String)->Int?{
        let people=labels.compactMap{label,box -> (String,CGRect)? in
            guard let person=owner(label) else{return nil}
            return (person,box)
        }
        guard people.count==2,people[0].0 != people[1].0,
              let me=people.first(where:{$0.0==name})?.1,
              let other=people.first(where:{$0.0 != name})?.1 else{return nil}
        let x=me.midX-other.midX,y=me.midY-other.midY
        if abs(x)>0.07 && abs(x)>2*abs(y){return x<0 ? 1:2}
        if abs(y)>0.045 && abs(y)>2*abs(x){return y>0 ? -1:-2}
        return nil
    }
}
final class CameraSurface:UIView{
    override class var layerClass:AnyClass{AVCaptureVideoPreviewLayer.self}
}
struct ReadProfiles:UIViewRepresentable{
    let name:String
    let found:(Int)->Void
    let failed:()->Void
    func makeCoordinator()->Reader{Reader(self)}
    func makeUIView(context:Context)->CameraSurface{
        let view=CameraSurface()
        let reader=context.coordinator
        let preview=view.layer as! AVCaptureVideoPreviewLayer
        preview.session=reader.session
        preview.videoGravity = .resizeAspect
        reader.start()
        return view
    }
    func updateUIView(_ view:CameraSurface,context:Context){}
    static func dismantleUIView(_ view:CameraSurface,coordinator:Reader){coordinator.stop()}
    final class Reader:NSObject,AVCaptureVideoDataOutputSampleBufferDelegate,@unchecked Sendable{
        let session=AVCaptureSession()
        let queue=DispatchQueue(label:"local.beam.names")
        let config:ReadProfiles
        var stopped=false
        var last=0.0,previous=0
        init(_ c:ReadProfiles){config=c}
        func stop(){queue.async{self.stopped=true;self.session.stopRunning()}}
        func start(){
            AVCaptureDevice.requestAccess(for:.video){[weak self] granted in
                guard let self else{return}
                self.queue.async{
                    guard !self.stopped else{return}
                    let output=AVCaptureVideoDataOutput()
                    guard granted,let camera=AVCaptureDevice.default(.builtInWideAngleCamera,for:.video,position:.back),
                          let input=try? AVCaptureDeviceInput(device:camera),self.session.canAddInput(input) else{
                        DispatchQueue.main.async{self.config.failed()};return
                    }
                    self.session.addInput(input)
                    output.alwaysDiscardsLateVideoFrames=true
                    output.setSampleBufferDelegate(self,queue:self.queue)
                    guard self.session.canAddOutput(output) else{DispatchQueue.main.async{self.config.failed()};return}
                    self.session.addOutput(output)
                    self.session.startRunning()
                }
            }
        }
        func captureOutput(_ output:AVCaptureOutput,didOutput sampleBuffer:CMSampleBuffer,from connection:AVCaptureConnection){
            let now=ProcessInfo.processInfo.systemUptime
            guard !stopped,now-last>0.45,let frame=CMSampleBufferGetImageBuffer(sampleBuffer) else{return}
            last=now
            let request=VNRecognizeTextRequest()
            request.recognitionLevel = .accurate
            request.usesLanguageCorrection=false
            request.customWords=["Sam","Ravi"]
            try? VNImageRequestHandler(cvPixelBuffer:frame,orientation:.right).perform([request])
            let labels=(request.results ?? []).compactMap{row->(String,CGRect)? in
                guard let text=row.topCandidates(1).first,text.confidence>0.55 else{return nil}
                return (text.string,row.boundingBox)
            }
            guard let n=Household.position(labels,name:config.name) else{previous=0;return}
            guard previous==n else{previous=n;return}
            stopped=true
            DispatchQueue.main.async{self.config.found(n)}
        }
    }
}
