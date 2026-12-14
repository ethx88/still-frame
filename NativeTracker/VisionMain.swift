import Foundation
import AVFoundation
import CoreGraphics
import CoreImage
import CoreVideo
import ImageIO
import Vision

private let nominalFrame = 1.0/60

private struct Frame {
    let t: Double
    let pixels: CVPixelBuffer
}

private final class Decoder {
    let asset: AVAsset
    let track: AVAssetTrack
    let duration: Double
    private let ctx = CIContext(options: [.cacheIntermediates: false])

    init(asset: AVAsset, track: AVAssetTrack, duration: Double) {
        self.asset=asset; self.track=track; self.duration=duration
    }

    private func scale(_ original: CVPixelBuffer) throws -> CVPixelBuffer {
        let w=CVPixelBufferGetWidth(original), h=CVPixelBufferGetHeight(original)
        guard w >= 2, h >= 2, max(w,h) <= 4096 else { throw TrackingFailure("Unsupported source dimensions.") }
        // 960 pixels on the long edge bounds memory while retaining enough
        // image detail to reject weak anchors. The renderer works at full size.
        let s=min(1,960/Double(max(w,h)))
        if s == 1 { return original }
        let outW=max(2,Int((Double(w)*s).rounded())), outH=max(2,Int((Double(h)*s).rounded()))
        var out: CVPixelBuffer?
        let opts=[kCVPixelBufferIOSurfacePropertiesKey as String: [:] as [String:Any]] as CFDictionary
        let status=CVPixelBufferCreate(kCFAllocatorDefault,outW,outH,kCVPixelFormatType_32BGRA,opts,&out)
        guard status == kCVReturnSuccess, let out else { throw TrackingFailure("Could not allocate a tracking frame.") }
        let img=CIImage(cvPixelBuffer: original).transformed(by: CGAffineTransform(scaleX:Double(outW)/Double(w),y:Double(outH)/Double(h)))
        ctx.render(img,to:out,bounds:CGRect(x:0,y:0,width:outW,height:outH),colorSpace:CGColorSpaceCreateDeviceRGB())
        return out
    }

    /// Decode only the requested portion and let the callback release or
    /// retain reduced frames. Returning false cancels once confidence is lost.
    func scan(start: Double, end: Double, visit: (Frame) throws -> Bool) throws {
        let a=max(0,start), b=min(duration,end)
        if b<=a { return }
        let reader=try AVAssetReader(asset:asset)
        reader.timeRange=CMTimeRange(start:CMTime(seconds:a,preferredTimescale:60_000),
                                     end:CMTime(seconds:b,preferredTimescale:60_000))
        let format=[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA]
        let video=AVAssetReaderTrackOutput(track:track,outputSettings:format)
        video.alwaysCopiesSampleData=false
        guard reader.canAdd(video) else { throw TrackingFailure("AVFoundation cannot decode this video track.") }
        reader.add(video)
        guard reader.startReading() else {
            if let error=reader.error { throw error }
            throw TrackingFailure("Could not start reading recording.")
        }
        defer { if reader.status == .reading { reader.cancelReading() } }
        var last = -Double.infinity
        while reader.status == .reading {
            // Confine unretained sample buffers and framework temporaries to
            // one frame, even when reading a long selection.
            let decision: Bool? = try autoreleasepool {
                guard let sample=video.copyNextSampleBuffer(),
                      let original=CMSampleBufferGetImageBuffer(sample) else { return nil }
                let t=CMTimeGetSeconds(CMSampleBufferGetPresentationTimeStamp(sample))
                guard t.isFinite else { throw TrackingFailure("A video frame has no usable timestamp.") }
                if t < a-1e-7 || t >= b-1e-7 { return true }
                guard t>last else { throw TrackingFailure("Unsupported non-monotonic video timestamps.") }
                last=t
                return try visit(Frame(t:t,pixels:scale(original)))
            }
            if decision != true {
                if decision == false { reader.cancelReading(); return }
                break
            }
        }
        guard reader.status == .completed else {
            if let error=reader.error { throw error }
            throw TrackingFailure("Vision could not read the full selected video interval.")
        }
    }
}

private func luma(_ frame: CVPixelBuffer, in box: MaskBox) -> [Double] {
    let w=CVPixelBufferGetWidth(frame), h=CVPixelBufferGetHeight(frame)
    guard [box.x,box.y,box.w,box.h].allSatisfy(\.isFinite),
          box.x>=0, box.y>=0, box.x+box.w<=1+1e-8, box.y+box.h<=1+1e-8,
          box.w*Double(w)>=10, box.h*Double(h)>=10,
          CVPixelBufferGetPixelFormatType(frame)==kCVPixelFormatType_32BGRA else { return [] }
    guard CVPixelBufferLockBaseAddress(frame,.readOnly) == kCVReturnSuccess else { return [] }
    defer { CVPixelBufferUnlockBaseAddress(frame,.readOnly) }
    guard let base=CVPixelBufferGetBaseAddress(frame)?.assumingMemoryBound(to:UInt8.self) else { return [] }
    let stride=CVPixelBufferGetBytesPerRow(frame), n=24
    func sample(_ ix: Int,_ iy: Int) -> Double {
        let p=base+min(h-1,max(0,iy))*stride+min(w-1,max(0,ix))*4
        return 0.0722*Double(p[0])+0.7152*Double(p[1])+0.2126*Double(p[2])
    }
    var patch:[Double]=[]
    patch.reserveCapacity(n*n)
    for j in 0..<n {
        let py=(box.y+box.h*(0.08+0.84*(Double(j)+0.5)/Double(n)))*Double(h)-0.5
        let y=Int(floor(py)), fy=py-Double(y)
        for i in 0..<n {
            let px=(box.x+box.w*(0.08+0.84*(Double(i)+0.5)/Double(n)))*Double(w)-0.5
            let x=Int(floor(px)), fx=px-Double(x)
            patch.append((sample(x,y)*(1-fx)+sample(x+1,y)*fx)*(1-fy)
                       + (sample(x,y+1)*(1-fx)+sample(x+1,y+1)*fx)*fy)
        }
    }
    return patch
}

private final class SequenceTracker {
    private let handler=VNSequenceRequestHandler()
    private let request:VNTrackObjectRequest
    private let seed:MaskSeed
    private let signature:[Double]
    private var previous:MaskBox

    init(seed:MaskSeed, box:MaskBox, signature:[Double]) {
        self.seed=seed; self.signature=signature; self.previous=box
        let observation=VNDetectedObjectObservation(boundingBox:CGRect(x:box.x,y:box.visionY,width:box.w,height:box.h))
        request=VNTrackObjectRequest(detectedObjectObservation:observation)
        request.trackingLevel = .accurate
    }

    func prime(_ anchor: Frame) -> Bool {
        // Establish a reference on the same image where the user placed the box.
        do {
            try handler.perform([request],on:anchor.pixels,orientation:.up)
            guard let observation=request.results?.first as? VNDetectedObjectObservation,
                  observation.confidence >= 0.75 else { return false }
            request.inputObservation=observation
            return true
        } catch { return false }
    }

    func advance(to frame:Frame) -> MaskBox? {
        do {
            try handler.perform([request],on:frame.pixels,orientation:.up)
            guard let observation=request.results?.first as? VNDetectedObjectObservation else { return nil }
            let r=observation.boundingBox
            let guess=MaskBox.fromVision(x:r.minX,y:r.minY,w:r.width,h:r.height)
            let score=patchScore(reference:signature,observed:luma(frame.pixels,in:guess))
            if let accepted=acceptedBox(guess,previous:previous,seed:seed,confidence:Double(observation.confidence),signature:score) {
                previous=accepted
                request.inputObservation=observation
                return accepted
            }
        } catch { return nil }
        return nil
    }
}

private func compute(source:URL,seed:MaskSeed) async throws -> MaskTrack {
    let asset=AVURLAsset(url:source)
    let tracks=try await asset.loadTracks(withMediaType:.video)
    guard let video=tracks.first else { throw TrackingFailure("No video track found.") }
    let transform=try await video.load(.preferredTransform)
    guard abs(transform.a-1)<1e-5, abs(transform.d-1)<1e-5, abs(transform.b)<1e-5,
          abs(transform.c)<1e-5, abs(transform.tx)<1e-5, abs(transform.ty)<1e-5 else {
        throw TrackingFailure("Vision preview supports upright Stillframe recordings only. Rotated sources are not tracked.")
    }
    let duration=CMTimeGetSeconds(try await asset.load(.duration))
    guard duration.isFinite, seed.end <= duration+nominalFrame else {
        throw TrackingFailure("The selected mask extends beyond the recording.")
    }
    let decoder=Decoder(asset:asset,track:video,duration:duration)
    let ref=seed.reference
    let initial=MaskBox(x:seed.x,y:seed.y,w:seed.width,h:seed.height)
    var anchor:Frame?
    // Use the picture shown at the chosen source time, not an arbitrary keyframe.
    try decoder.scan(start:ref-0.25,end:ref+nominalFrame) { frame in
        if frame.t <= ref+1e-7 { anchor=frame }
        else if anchor==nil && frame.t-ref<=nominalFrame { anchor=frame; return false }
        else { return false }
        return true
    }
    guard let anchor, abs(anchor.t-ref)<=0.14 else {
        return buildTrack(seed:seed,points:[],gaps:[])
    }
    let signature=luma(anchor.pixels,in:initial)
    guard patchScore(reference:signature,observed:signature)>0.9 else {
        return buildTrack(seed:seed,points:[],gaps:[])
    }

    var points=[MaskPoint(t:ref,x:initial.x,y:initial.y)], gaps:[LostSpan]=[]
    let ascending=SequenceTracker(seed:seed,box:initial,signature:signature)
    guard ascending.prime(anchor) else { return buildTrack(seed:seed,points:[],gaps:[]) }
    var last=anchor.t, failed=false
    try decoder.scan(start:max(ref,anchor.t+1e-6),end:seed.end) { frame in
        if frame.t<=anchor.t+1e-7 { return true }
        guard frame.t-last <= 0.14,
              let box=ascending.advance(to:frame) else {
            failed=true
            return false
        }
        last=frame.t
        points.append(MaskPoint(t:frame.t,x:box.x,y:box.y))
        guard points.count < 6000 else { failed=true; return false }
        return true
    }
    // Expand uncertain coverage by one source tick. Never extend the last
    // accepted position over a long unsupported or undecoded tail.
    if failed || seed.end-max(last,ref)>0.14 {
        gaps.append(LostSpan(start:max(ref,last-nominalFrame),end:seed.end))
    }

    let descending=SequenceTracker(seed:seed,box:initial,signature:signature)
    last=anchor.t; failed=false
    var right=min(ref,anchor.t)
    if right > seed.start && !descending.prime(anchor) { failed=true }
    while right>seed.start && !failed {
        // Small, bounded reverse chunks; no movie frames are written to disk.
        let left=max(seed.start,right-0.25)
        var frames:[Frame]=[]
        try decoder.scan(start:left,end:right) { frame in
            guard frames.count < 48 else { failed=true; return false }
            frames.append(frame)
            return true
        }
        if failed { break }
        for frame in frames.reversed() {
            guard frame.t<last-1e-7 else { continue }
            guard last-frame.t <= 0.14, points.count<6000,
                  let box=descending.advance(to:frame) else { failed=true; break }
            last=frame.t
            points.append(MaskPoint(t:frame.t,x:box.x,y:box.y))
        }
        right=left
    }
    if failed || last-seed.start>0.14 {
        gaps.append(LostSpan(start:seed.start,end:min(ref,last+nominalFrame)))
    }
    return buildTrack(seed:seed,points:points,gaps:gaps)
}

@main
private struct StillframeVisionTracker {
    static func main() async {
        do {
            let args=Array(CommandLine.arguments.dropFirst())
            if args==["--version"] { print("stillframe-vision-tracker 0.1"); return }
            guard args.count==6 else { throw TrackingFailure("Usage: stillframe-track-mask --source VIDEO --mask MASK.json --output OUT.json") }
            var pair:[String:URL]=[:]
            for i in stride(from:0,to:args.count,by:2) {
                let flag=args[i]
                guard ["--source","--mask","--output"].contains(flag),pair[flag]==nil,!args[i+1].isEmpty,
                      !args[i+1].hasPrefix("--") else { throw TrackingFailure("Invalid tracker arguments.") }
                pair[flag]=URL(fileURLWithPath:args[i+1]).standardizedFileURL
            }
            guard let source=pair["--source"],let mask=pair["--mask"],let output=pair["--output"],
                  source.isFileURL,mask.isFileURL,output.isFileURL,
                  output.resolvingSymlinksInPath() != source.resolvingSymlinksInPath(),
                  output.resolvingSymlinksInPath() != mask.resolvingSymlinksInPath(),
                  (try source.resourceValues(forKeys:[.isRegularFileKey])).isRegularFile==true,
                  (try mask.resourceValues(forKeys:[.isRegularFileKey,.fileSizeKey])).isRegularFile==true,
                  ((try mask.resourceValues(forKeys:[.fileSizeKey])).fileSize ?? 100_000) < 16_384
            else { throw TrackingFailure("Tracking requires local source, seed and separate output files.") }
            let seed=try JSONDecoder().decode(MaskSeed.self,from:Data(contentsOf:mask))
            try seed.validate()
            let result=try await compute(source:source,seed:seed)
            try JSONEncoder().encode(result).write(to:output,options:.atomic)
        } catch {
            FileHandle.standardError.write(Data(("Apple Vision tracking failed: "+error.localizedDescription+"\n").utf8))
            exit(EXIT_FAILURE)
        }
    }
}
