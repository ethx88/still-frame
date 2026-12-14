import Foundation
#if os(Linux)
import Glibc
#else
import Darwin
#endif

func binary(_ name:String)throws->URL {
    let switchName="STILLFRAME_"+name.uppercased()
    let env=ProcessInfo.processInfo.environment
    let candidate=env[switchName]
    let fm=FileManager.default
    if let candidate, candidate.hasPrefix("/"),fm.isExecutableFile(atPath:candidate) {
        return URL(fileURLWithPath:candidate)
    }
    if candidate != nil { throw TrackingFailure("Configured "+name+" is not an executable absolute path.") }
    for d in (env["PATH"] ?? "/usr/bin:/bin").split(separator:":") where d.hasPrefix("/") {
        let p=String(d)+"/"+name
        if fm.isExecutableFile(atPath:p) { return URL(fileURLWithPath:p) }
    }
    throw TrackingFailure("Could not find "+name+".")
}

func process(_ bin:String,_ args:[String])throws->(Process,Pipe) {
    let p=Process(), pipe=Pipe()
    p.executableURL=try binary(bin); p.arguments=args; p.standardOutput=pipe
    p.standardInput=FileHandle.nullDevice; p.standardError=FileHandle.nullDevice
    try p.run()
    return(p,pipe)
}

func output(_ bin:String,_ args:[String])throws->Data {
    let (p,pipe)=try process(bin,args)
    let data=pipe.fileHandleForReading.readDataToEndOfFile()
    p.waitUntilExit()
    if p.terminationStatus != 0 { throw TrackingFailure(bin+" could not read the recording.") }
    return data
}

func metadata(_ source:URL)throws->(Int,Int,Double,Double) {
    let data=try output("ffprobe",["-v","error","-protocol_whitelist","file","-select_streams","v:0",
        "-show_entries","stream=width,height,start_time,duration:stream_tags=rotate:stream_side_data=side_data_type,displaymatrix,rotation:format=duration","-of","json",source.path])
    guard let json=try JSONSerialization.jsonObject(with:data) as? [String:Any],
          let v=(json["streams"] as? [[String:Any]])?.first,
          let w=v["width"] as? Int,let h=v["height"] as? Int,min(w,h)>=2,max(w,h)<=4096,
          let f=json["format"] as? [String:Any],let ds=f["duration"] as? String,
          let d=Double(ds),d.isFinite,d>0
    else { throw TrackingFailure("Unsupported video or missing duration.") }
    if let legacy=(v["tags"] as? [String:Any])?["rotate"] {
        guard let text=legacy as? String,let value=Double(text),value.isFinite,value.truncatingRemainder(dividingBy:360)==0 else {
            throw TrackingFailure("Normalize rotated media before choosing a mask.")
        }
    }
    for info in (v["side_data_list"] as? [[String:Any]]) ?? [] where info["side_data_type"] as? String == "Display Matrix" {
        let lines=(info["displaymatrix"] as? String ?? "").split(whereSeparator:\.isNewline)
        let raw=lines.flatMap { line -> [Substring] in
            let parts=line.split(separator:":",maxSplits:1)
            return parts.count==2 ? parts[1].split(whereSeparator:\.isWhitespace) : []
        }
        guard raw.count==9,raw.compactMap({Int($0)})==[65536,0,0,0,65536,0,0,0,1073741824] else {
            throw TrackingFailure("Normalize rotated or mirrored media before choosing a mask.")
        }
    }
    let raw=Double(v["start_time"] as? String ?? "0") ?? 0
    let start=raw.isFinite ? max(0,raw) : 0
    // A muxer can report format.duration as a span rather than an
    // absolute end. The track's own finite span resolves the distinction.
    // Do not add start_time to the format duration: it may already include
    // this track's initial gap (or another track's media).
    let streamSpan=Double(v["duration"] as? String ?? "") ?? 0
    let streamEnd=start+streamSpan
    let end=start>0 && streamSpan>0 && streamEnd.isFinite ? max(d,streamEnd) : d
    return(w,h,end,start)
}

func scan(source:URL,first:Int,stop:Int,width:Int,height:Int,delay:Double,native:(Int,Int)?,body:(Data,Data?)throws->Void)throws {
    let delayText=String(format:"%.9f",locale:Locale(identifier:"en_US_POSIX"),delay)
    let clock="setpts=PTS-STARTPTS+"+delayText+"/TB,tpad=stop_mode=clone:stop=1,"
        + "fps=60:start_time=0,tpad=stop_mode=clone:stop_duration=2,"
        + "trim=start_frame=\(first):end_frame=\(stop)"
    let reduced="scale=\(width):\(height):flags=area,format=gray"
    let graph:[String]
    let count:Int
    if let (nw,nh)=native {
        // Three strips fit under the full-size frame without zero padding.
        // This path is enabled only at 1920 × 1080 (preview 640 × 360).
        guard nw==3*width,height%3==0 else {
            throw TrackingFailure("Unsupported full-resolution decoder layout.")
        }
        let strip=height/3
        let cuts=(0..<3).map { "[s\($0)]crop=\(width):\(strip):0:\($0*strip)[p\($0)];" }.joined()
        graph=["-filter_complex_threads","2","-filter_complex",
            "[0:v]"+clock+",split=2[large][small];[large]format=gray[gray];[small]"+reduced
            + ",gblur=sigma=1.25:steps=2,split=3[s0][s1][s2];"+cuts
            + "[p0][p1][p2]hstack=inputs=3[preview];[gray][preview]vstack[out]","-map","[out]"]
        count=nw*(nh+strip)
    } else {
        graph=["-map","0:v:0","-vf",clock+","+reduced]
        count=width*height
    }
    let (p,pipe)=try process("ffmpeg",["-nostdin","-v","error","-xerror","-threads","2","-filter_threads","2",
        "-protocol_whitelist","file","-i",source.path]+graph+["-an","-sn","-dn",
        "-frames:v",String(stop-first),"-fps_mode","passthrough","-c:v","rawvideo","-threads:v","1","-f","rawvideo","pipe:1"])
    let handle=pipe.fileHandleForReading
    defer {
        try? handle.close()
        if p.isRunning { p.terminate();p.waitUntilExit() }
    }
    for _ in first..<stop {
        // Fill one frame buffer directly from the decoder. Do not build
        // the frame one allocated Foundation Data fragment at a time.
        var data=Data(count:count)
        try data.withUnsafeMutableBytes { (buffer:UnsafeMutableRawBufferPointer) in
            guard let base=buffer.baseAddress else {
                throw TrackingFailure("Could not allocate a decoder frame.")
            }
            var filled=0
            while filled<count {
                let n=read(handle.fileDescriptor,base.advanced(by:filled),count-filled)
                if n<0 && errno==EINTR { continue }
                guard n>0 else {
                    throw TrackingFailure("FFmpeg could not decode the full selected interval.")
                }
                filled += n
            }
        }
        if let (nw,nh)=native {
            var preview=Data(count:width*height)
            data.withUnsafeBytes { (rows:UnsafeRawBufferPointer) in
                preview.withUnsafeMutableBytes { (dest:UnsafeMutableRawBufferPointer) in
                    guard let source=rows.baseAddress,let base=dest.baseAddress else { return }
                    let strip=height/3
                    for y in 0..<height {
                        let offset=(nh+y%strip)*nw+(y/strip)*width
                        base.advanced(by:y*width).copyMemory(from:source.advanced(by:offset),byteCount:width)
                    }
                }
            }
            try body(preview,data.prefix(nw*nh))
        } else {
            try body(data,nil)
        }
    }
    p.waitUntilExit()
    if p.terminationStatus != 0 { throw TrackingFailure("FFmpeg failed to finish decoding.") }
}

func compute(_ source:URL,_ seed:MaskSeed)throws->MaskTrack {
    let (w,h,d,delay)=try metadata(source)
    guard seed.end<=d+1.0/60 else { throw TrackingFailure("The mask extends beyond the source.") }
    let scale=min(1.0,640/Double(max(w,h)))
    let width=max(2,Int((scale*Double(w)).rounded())),height=max(2,Int((scale*Double(h)).rounded()))
    let first=Int(floor(seed.start*60+1e-8)),stop=max(first+1,Int(ceil(seed.end*60-1e-8)))
    let anchor=min(stop-1,max(first,Int(floor(seed.reference*60+1e-8))))
    // The dual-resolution path is qualified for 1080p landscape only.
    let native:(Int,Int)? = w==1920 && h==1080 ? (w,h) : nil
    var model:SwiftMatcher?, precise:SwiftMatcher?
    var frames:[SwiftMatch?]=[], previous:Data?, previousFull:Data?, found:SwiftMatch?

    func setReference(_ data:Data,_ full:Data?) {
        model=SwiftMatcher(frame:data,width:width,height:height,seed:seed)
        if let full { precise=SwiftMatcher(frame:full,width:w,height:h,seed:seed,dense:true) }
    }
    func appendFrame(_ data:Data,_ full:Data?,_ matcher:SwiftMatcher) {
        let t=Double(first+frames.count)/60
        if data != previous || full != previousFull {
            found=matcher.locate(data,native:full,precise:precise)
            previous=data;previousFull=full
        }
        frames.append(t>=delay-1.0/60 && t<d ? found : nil)
    }
    // A late mask with an early anchor does not need a separate decoder
    // pass over the project prefix. Keep at most six frames until the anchor
    // arrives (<15 MiB raw at 1080p). Keep the exact same source clock.
    let lead=anchor-first
    if first>=20*60 && lead<=6 {
        enum StopScan:Error { case unusableAnchor }
        var pending:[(Data,Data?)]=[]
        pending.reserveCapacity(lead)
        do {
            try scan(source:source,first:first,stop:stop,width:width,height:height,delay:delay,native:native) { data,full in
                if let matcher=model {
                    appendFrame(data,full,matcher)
                } else if pending.count<lead {
                    pending.append((data,full))
                } else {
                    setReference(data,full)
                    guard let matcher=model,matcher.usable else { throw StopScan.unusableAnchor }
                    for (before,beforeFull) in pending { appendFrame(before,beforeFull,matcher) }
                    pending.removeAll()
                    appendFrame(data,full,matcher)
                }
            }
        } catch StopScan.unusableAnchor {
            return buildTrack(seed:seed,points:[],gaps:[])
        }
    } else {
        try scan(source:source,first:anchor,stop:anchor+1,width:width,height:height,delay:delay,native:native,body:setReference)
        guard let matcher=model,matcher.usable else {
            return buildTrack(seed:seed,points:[],gaps:[])
        }
        try scan(source:source,first:first,stop:stop,width:width,height:height,delay:delay,native:native) { data,full in
            appendFrame(data,full,matcher)
        }
    }
    return trackFrames(frames,first:first,anchorIndex:anchor-first,seed:seed,precise:native != nil)
}

@main
struct StillframeSwiftTracker {
    static func main() {
        do {
            let args=Array(CommandLine.arguments.dropFirst())
            if args==["--version"] { print("stillframe-swift-tracker 0.1");return }
            guard args.count==6 else { throw TrackingFailure("Usage: stillframe-track-swift --source VIDEO --mask MASK.json --output OUT.json") }
            var files:[String:URL]=[:]
            for i in stride(from:0,to:args.count,by:2) {
                guard ["--source","--mask","--output"].contains(args[i]),files[args[i]]==nil else { throw TrackingFailure("Invalid tracker flags.") }
                files[args[i]]=URL(fileURLWithPath:args[i+1]).standardizedFileURL
            }
            guard let source=files["--source"],let seed=files["--mask"],let out=files["--output"],
                  ![source,seed].map({$0.resolvingSymlinksInPath()}).contains(out.resolvingSymlinksInPath()),
                  try source.resourceValues(forKeys:[.isRegularFileKey]).isRegularFile==true,
                  try seed.resourceValues(forKeys:[.isRegularFileKey]).isRegularFile==true,
                  ((try seed.resourceValues(forKeys:[.fileSizeKey])).fileSize ?? 999_999)<16_384
            else { throw TrackingFailure("Use local input files and a separate output.") }
            let mask=try JSONDecoder().decode(MaskSeed.self,from:Data(contentsOf:seed))
            try mask.validate()
            let payload=try compute(source,mask)
            try JSONEncoder().encode(payload).write(to:out,options:.atomic)
        } catch {
            FileHandle.standardError.write(Data(("Swift mask tracking failed: "+error.localizedDescription+"\n").utf8))
            exit(EXIT_FAILURE)
        }
    }
}
