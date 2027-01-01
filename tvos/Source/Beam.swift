import SwiftUI
import UIKit

@main struct BeamApp: App {
    var body: some Scene { WindowGroup { Dashboard() } }
}
struct Config: Decodable { let base, key:String }
struct Photo: Decodable, Identifiable { let id:String; let date:String? }
struct Gallery: Decodable { let items:[Photo]; let note:String }
struct StateInfo: Decodable { let tv:String; let apps:[String] }
struct Video: Decodable, Identifiable { let title,channel,id:String }
struct Cue:Decodable {let time:Double;let text,cmd:String}
struct RequestBody: Encodable { let query:String; var search=false }
enum BeamError: LocalizedError {
    case message(String)
    var errorDescription:String? { switch self { case .message(let s):return s } }
}
enum API {
    static let cfg=try? JSONDecoder().decode(Config.self,from:Data(contentsOf:Bundle.main.url(forResource:"House",withExtension:"json")!))
    static func fetch(_ path:String, _ body:RequestBody?=nil) async throws -> Data {
        guard let c=cfg, let link=URL(string:c.base+path) else {throw BeamError.message("Run the installer on your Mac again.")}
        var r=URLRequest(url:link,cachePolicy:.reloadIgnoringLocalCacheData,timeoutInterval:55)
        r.setValue("Bearer "+c.key,forHTTPHeaderField:"Authorization")
        if let b=body {r.httpMethod="POST";r.httpBody=try JSONEncoder().encode(b);r.setValue("application/json",forHTTPHeaderField:"Content-Type")}
        let (data,res)=try await URLSession.shared.data(for:r)
        switch (res as? HTTPURLResponse)?.statusCode {
        case 200: return data
        case 403: throw BeamError.message("This TV is not recognized. Wake the Mac and try again.")
        default:throw BeamError.message("Beam couldn’t reach this item. Check your Mac and photo drive.")
        }
    }
}
struct Picture: View {
    let id:String
    var large=false
    @State private var image:UIImage?
    @State private var missing=false
    var body: some View {
        GeometryReader { g in
            ZStack {
                Color.white.opacity(0.055)
                if let img=image {
                    Image(uiImage:img).resizable().aspectRatio(contentMode:large ? .fit : .fill).frame(width:g.size.width,height:g.size.height).clipped()
                } else if missing {Text("Check the photo drive").font(.caption)}
                else { ProgressView() }
            }.frame(width:g.size.width,height:g.size.height)
        }.task(id:id) {
            image=nil;missing=false
            do {
                let bytes=try await API.fetch("/tv/image/"+id+(large ? "?large=1":""))
                try Task.checkCancellation()
                image=UIImage(data:bytes);missing=image==nil
            } catch { if !Task.isCancelled {missing=true} }
        }
    }
}
struct Slide:View {
    let items:[Photo]
    @State var position:Int
    @State var running:Bool
    @Environment(\.dismiss) var dismiss
    func move(_ n:Int){position=(position+items.count+n)%items.count}
    var body:some View {
        ZStack(alignment:.bottom) {
            Color.black.ignoresSafeArea()
            Picture(id:items[position].id,large:true).ignoresSafeArea()
            if !running {
                HStack(spacing:44) {
                    Button("Previous"){move(-1)}
                    Button("Play"){running=true}
                    Text("\(position+1) / \(items.count)")
                    Button("Next"){move(1)}
                    Button("Done"){dismiss()}
                }.padding(36).background(.ultraThinMaterial,in:Capsule()).padding(.bottom,30)
            } else {
                Button("Pause"){running=false}.opacity(0.015).accessibilityLabel("Pause slideshow")
            }
        }.onExitCommand {dismiss()}.onPlayPauseCommand {running.toggle()}
        .onMoveCommand { d in if running {if d == .left {move(-1)} else if d == .right {move(1)}} }
        .onReceive(NotificationCenter.default.publisher(for:Notification.Name("slideControl"))){n in
            switch n.object as? String {case "next":move(1);case "previous":move(-1);case "pause":running.toggle();default:break}
        }
        .task(id:running){while running && !Task.isCancelled {do{try await Task.sleep(nanoseconds:6_000_000_000);try Task.checkCancellation();move(1)}catch{return}}}
    }
}
struct Launch:Identifiable {let id=UUID();let start:Int;let play:Bool}
struct Dashboard:View {
    @State private var apps=[String]()
    @State private var pictures=[Photo]()
    @State private var videos=[Video]()
    @State private var input=""
    @State private var status="Connecting to your Mac…"
    @State private var online=false
    @State private var show:Launch?
    @State private var request=UUID()
    @State private var last=Date().timeIntervalSince1970
    @Environment(\.scenePhase) private var phase
    @State private var title="Wedding memories"
    let picks=["Just us","Us dancing","Haldi","Pre-wedding","Day 1","Day 2","Surprise me"]
    func run(_ progress:String,_ action:@escaping () async throws -> Void) {
        status=progress
        Task { @MainActor in
            do {try await action()} catch {
                status=(error as? BeamError)?.localizedDescription ?? "Wake your Mac, connect to the same Wi-Fi and choose Reconnect."
            }
        }
    }
    func connect(){
        run("Connecting…"){
            let state=try JSONDecoder().decode(StateInfo.self,from:try await API.fetch("/state"))
            self.apps=state.apps;online = !state.tv.isEmpty
            status=online ? "Living Room connected" : "Remote reconnecting. Try again in a moment."
        }
    }
    func send(_ q:String){
        run("Sending…"){ let data=try await API.fetch("/command",RequestBody(query:q));status=String(decoding:data,as:UTF8.self) }
    }
    func photos(_ q:String, auto:Bool=false){
        let key=UUID();request=key;videos=[];pictures=[]
        run("Finding wedding photos…"){
            var u=URLComponents();u.queryItems=[URLQueryItem(name:"q",value:q)]
            let data=try await API.fetch("/tv/search?"+(u.percentEncodedQuery ?? ""))
            let g=try JSONDecoder().decode(Gallery.self,from:data)
            guard key==request else{return}
            pictures=g.items;title=q.isEmpty ? "Wedding memories":q
            if auto && !g.items.isEmpty && phase == .active {show=Launch(start:0,play:true)}
            status=g.items.isEmpty ? "No matches. Try a different phrase.":g.note
        }
    }
    func searchVideo(){
        let key=UUID();request=key;let q=input
        if q.isEmpty {send("open YouTube");return}
        pictures=[];videos=[]
        run("Searching YouTube…"){
            let data=try await API.fetch("/command",RequestBody(query:q,search:true))
            guard key==request else{return}
            videos=try JSONDecoder().decode([Video].self,from:data);status=videos.isEmpty ? "No results.":"Choose a video."
        }
    }
    var body:some View {
        ZStack {
            LinearGradient(colors:[Color(red:0.18,green:0.15,blue:0.31),Color(red:0.045,green:0.046,blue:0.08)],startPoint:.topLeading,endPoint:.bottomTrailing).ignoresSafeArea()
            ScrollView {
                VStack(alignment:.leading,spacing:34){
                    HStack {
                        Label("BEAM",systemImage:"play.fill").font(.headline).tracking(5).foregroundStyle(.purple.opacity(0.95))
                        Spacer()
                        Circle().fill(online ? .mint : .orange).frame(width:15,height:15)
                        Text("Living Room").font(.caption)
                        Button("Reconnect"){connect()}.font(.caption)
                    }
                    Text("What do you want to watch?").font(.system(size:66,weight:.semibold))
                    HStack(spacing:28){
                        TextField("Try “us dancing” or a video title",text:$input).onSubmit{photos(input)}
                        Button("Our photos"){photos(input)}
                        Button("YouTube"){searchVideo()}
                    }
                    Text(status).font(.caption).foregroundStyle(.secondary).lineLimit(2)
                    ScrollView(.horizontal,showsIndicators:false){
                        HStack(spacing:26){ForEach(["Netflix","Disney+","YouTube","Prime Video","Hulu","Peacock","TV","Music"].filter{apps.contains($0)},id:\.self){a in
                            Button(a=="TV" ? "Apple TV":a){send("open "+a)}
                        }}.padding(18)
                    }
                    ForEach(videos){v in Button {send("https://youtu.be/"+v.id)} label:{
                        VStack(alignment:.leading){Text(v.title).lineLimit(1);Text(v.channel).font(.caption)}.frame(maxWidth:.infinity,alignment:.leading)
                    }}
                    HStack{Text("Ravi & Sam").font(.title2);Spacer();Text("Wedding archive  ·  2024").font(.caption).foregroundStyle(.secondary)}
                    ScrollView(.horizontal,showsIndicators:false){
                        HStack(spacing:26){ForEach(picks,id:\.self){q in Button(q){photos(q)}}}.padding(18)
                    }
                    if !pictures.isEmpty {
                        HStack{Text(title).font(.headline);Spacer();Button("Play slideshow"){show=Launch(start:0,play:true)}}
                        LazyVGrid(columns:Array(repeating:GridItem(.flexible(),spacing:32),count:4),spacing:32){
                            ForEach(Array(pictures.enumerated()),id:\.element.id){i,p in
                                Button{show=Launch(start:i,play:false)}label:{Picture(id:p.id).frame(height:230).clipShape(RoundedRectangle(cornerRadius:22))}.buttonStyle(.card)
                            }
                        }
                    }
                }.padding(36)
            }
        }.preferredColorScheme(.dark).onAppear{connect()}
        .task(id: phase){
            guard phase == .active else{return}
            last=Date().timeIntervalSince1970
            while !Task.isCancelled {
                do{
                    try await Task.sleep(nanoseconds:1_500_000_000)
                    let cue=try JSONDecoder().decode(Cue.self,from:try await API.fetch("/tv/remote"))
                    if cue.time>last && !Task.isCancelled {
                        last=cue.time
                        if cue.cmd=="show" {show=nil;photos(cue.text,auto:true)}
                        else if cue.cmd=="stop" {show=nil}
                        else {NotificationCenter.default.post(name:Notification.Name("slideControl"),object:cue.cmd)}
                    }
                }catch{if Task.isCancelled{return}}
            }
        }
        .fullScreenCover(item:$show){v in Slide(items:pictures,position:v.start,running:v.play)}
    }
}
