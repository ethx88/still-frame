import Foundation

struct SwiftMatch {
    let x: Double
    let y: Double
    let error: Double
    let exclusive: Bool

    init(x:Double,y:Double,error:Double,exclusive:Bool=false) {
        self.x=x; self.y=y; self.error=error; self.exclusive=exclusive
    }
}

/// A local, CPU-only fixed-size matcher. Uses the unchanging anchor for every
/// frame, never letting a nearby similar object become the new reference.
struct SwiftMatcher {
    let width:Int, height:Int, dx:Int, dy:Int, left:Int, top:Int
    let seed:MaskSeed
    let offsets:[Int], reference:[Int], coarse:[Int]
    let usable:Bool

    init(frame:Data,width:Int,height:Int,seed:MaskSeed,dense:Bool=false) {
        self.width=width; self.height=height; self.seed=seed
        let w=max(1, min(width,Int((seed.width*Double(width)).rounded())))
        let h=max(1, min(height,Int((seed.height*Double(height)).rounded())))
        dx=w; dy=h
        let x=max(0,min(width-w,Int((seed.x*Double(width)).rounded())))
        let y=max(0,min(height-h,Int((seed.y*Double(height)).rounded())))
        left=x; top=y
        guard width>0,height>0,frame.count==width*height,w>=10,h>=10 else {
            offsets=[];reference=[];coarse=[];usable=false;return
        }
        var off:[Int]=[]
        let rows=dense ? 20 : 8, cols=dense ? 28 : 12
        for row in 0..<rows {
            let sy=min(h-2,max(1,Int((0.09+0.82*(Double(row)+0.5)/Double(rows))*Double(h))))
            for col in 0..<cols {
                let sx=min(w-2,max(1,Int((0.09+0.82*(Double(col)+0.5)/Double(cols))*Double(w))))
                off.append(sy*width+sx)
            }
        }
        offsets=off
        let ref=frame.withUnsafeBytes { bytes -> [Int] in
            let p=bytes.bindMemory(to:UInt8.self)
            return off.map{Int(p[y*width+x+$0])}
        }
        reference=ref
        let sorted=ref.indices.sorted{ref[$0]<ref[$1]}
        coarse=[sorted[2],sorted[8],sorted[19],sorted[76],sorted[87],sorted[93]]
        let mean=Double(ref.reduce(0,+))/Double(ref.count)
        let variance=ref.reduce(0.0){ let z=Double($1)-mean; return $0+z*z }/Double(ref.count)
        usable=(variance>=68)
    }

    private struct Candidate {
        let index:Int, loss:Int
    }

    func locate(_ frame:Data, native:Data?=nil, precise:SwiftMatcher?=nil)->SwiftMatch? {
        guard usable,frame.count==width*height else { return nil }
        return frame.withUnsafeBytes { bytes -> SwiftMatch? in
            let p=bytes.bindMemory(to:UInt8.self)
            // Keep one candidate per 3x3 position tile; competitors outside
            // the local pixel plateau must be ruled out on the full frame.
            let tileWidth=(width - dx)/3+1, tileHeight=(height-dy)/3+1
            let missing=Candidate(index:-1,loss:Int.max)
            var tiles=[Candidate](repeating:missing,count:tileWidth*tileHeight)
            // At HD, the blurred coarse pass proposes candidates only. Its
            // wider gate retains replicas for the separate dense match.
            let proposing=precise != nil
            let limit=offsets.count*(proposing ? 15 : 12)
            let firstGate=proposing ? 110 : 65, pairedGate=proposing ? 180 : 112
            let maxOutliers=proposing ? 11 : 7
            let co=coarse.map{offsets[$0]}, cr=coarse.map{reference[$0]}
            for y in 0...height-dy {
                let base=y*width, tBase=(y/3)*tileWidth
                for x in 0...width-dx {
                    let i=base+x
                    let a=abs(Int(p[i+co[0]])-cr[0])+abs(Int(p[i+co[1]])-cr[1])+abs(Int(p[i+co[2]])-cr[2])
                    if a>firstGate { continue }
                    let b=abs(Int(p[i+co[3]])-cr[3])+abs(Int(p[i+co[4]])-cr[4])+abs(Int(p[i+co[5]])-cr[5])
                    if a+b>pairedGate { continue }
                    let tile=tBase+x/3
                    let stop=min(limit,tiles[tile].loss)
                    var sum=0, large=0
                    for j in offsets.indices {
                        let d=abs(Int(p[i+offsets[j]])-reference[j])
                        sum += d
                        if d>42 { large+=1 }
                        if sum>=stop || large>maxOutliers { break }
                    }
                    if sum<stop && large<=maxOutliers { tiles[tile]=Candidate(index:i,loss:sum) }
                }
            }
            guard let best=tiles.min(by:{$0.loss<$1.loss}),best.index>=0 else { return nil }
            if let native,let precise {
                return refine(tiles, frame:native, precise:precise)
            }
            let x=best.index%width, y=best.index/width
            let margin=offsets.count*2
            for cand in tiles where cand.index>=0 && cand.loss<=best.loss+margin {
                let bx=cand.index%width, by=cand.index/width
                if abs(bx-x)>3 || abs(by-y)>3 { return nil }
            }
            let xx=seed.x+Double(x-left)/Double(width),yy=seed.y+Double(y-top)/Double(height)
            guard xx >= -0.5/Double(width), yy >= -0.5/Double(height),
                  xx+seed.width<=1+0.5/Double(width),yy+seed.height<=1+0.5/Double(height)
            else { return nil }
            return SwiftMatch(x:max(0,min(1-seed.width,xx)),y:max(0,min(1-seed.height,yy)),error:Double(best.loss)/Double(offsets.count))
        }
    }
    /// At reduced resolution the same patch can look different a fraction of
    /// a pixel away. Refine all viable regions against the original luma, not
    /// just the coarse winner: a nearby duplicate must remain ambiguous.
    private func refine(_ tiles:[Candidate],frame:Data,precise:SwiftMatcher)->SwiftMatch? {
        guard precise.usable,frame.count==precise.width*precise.height else { return nil }
        let candidates=tiles.filter{$0.index>=0}
        guard !candidates.isEmpty,candidates.count<=96 else { return nil }
        let sx=Double(precise.width)/Double(width), sy=Double(precise.height)/Double(height)
        let rx=Int(ceil(2*sx)), ry=Int(ceil(2*sy))
        let ni=precise.offsets.count
        return frame.withUnsafeBytes { bytes -> SwiftMatch? in
            let p=bytes.bindMemory(to:UInt8.self)
            var scores=[Int:Int]()
            let limit=ni*12, maximumOutliers=Int(Double(ni)*0.075)
            for c in candidates {
                let xx=precise.left+Int((Double(c.index%width-left)*sx).rounded())
                let yy=precise.top+Int((Double(c.index/width-top)*sy).rounded())
                let x0=max(0,xx-rx),x1=min(precise.width-precise.dx,xx+rx)
                let y0=max(0,yy-ry),y1=min(precise.height-precise.dy,yy+ry)
                if x0>x1 || y0>y1 { continue }
                for y in y0...y1 {
                    for x in x0...x1 {
                        let i=y*precise.width+x
                        if scores[i] != nil { continue }
                        var sum=0,large=0
                        for j in precise.offsets.indices {
                            let d=abs(Int(p[i+precise.offsets[j]])-precise.reference[j])
                            sum += d
                            if d>42 { large+=1 }
                            if sum>=limit || large>maximumOutliers { break }
                        }
                        scores[i]=(sum<limit && large<=maximumOutliers) ? sum : limit
                    }
                }
            }
            guard let best=scores.min(by:{$0.value==$1.value ? $0.key<$1.key : $0.value<$1.value}),
                  best.value<limit else { return nil }
            let x=best.key%precise.width,y=best.key/precise.width
            var exclusive=true
            for c in scores where c.value<limit && c.value<=best.value+5*ni {
                if abs(c.key%precise.width-x)>4 || abs(c.key/precise.width-y)>4 {
                    if c.value<=best.value+2*ni { return nil }
                    exclusive=false
                }
            }
            let xx=seed.x+Double(x-precise.left)/Double(precise.width)
            let yy=seed.y+Double(y-precise.top)/Double(precise.height)
            guard xx >= -0.5/Double(precise.width),yy >= -0.5/Double(precise.height),
                  xx+seed.width <= 1+0.5/Double(precise.width),
                  yy+seed.height <= 1+0.5/Double(precise.height) else { return nil }
            return SwiftMatch(x:max(0,min(1-seed.width,xx)),y:max(0,min(1-seed.height,yy)),
                              error:Double(best.value)/Double(ni),exclusive:exclusive)
        }
    }

}

func trackFrames(_ frames:[SwiftMatch?], first:Int, anchorIndex:Int, seed:MaskSeed, precise:Bool=false)->MaskTrack {
    let full=MaskTrack(keyframes:[],lost:[LostSpan(start:seed.start,end:seed.end)])
    guard frames.indices.contains(anchorIndex),let anchor=frames[anchorIndex],
          abs(anchor.x-seed.x)<1e-7,abs(anchor.y-seed.y)<1e-7 else { return full }
    var candidates=frames
    for step in [-1,1] {
        var i=anchorIndex+step, last=anchorIndex
        while frames.indices.contains(i) {
            defer { i += step }
            guard let q=candidates[i],let p=candidates[last] else { continue }
            let d=max(abs(q.x-p.x),abs(q.y-p.y))
            let age=abs(i-last)
            let normalLimit=min(0.20,0.045*Double(age))
            // locate() already searches globally and rejects competing matches.
            // Trust a large one-tick move only when both frames strongly
            // match the original template. Do not loosen the recovery gate.
            // In full-resolution matches a larger separation from the next
            // candidate can absorb small H.264 luma changes between frames.
            let fastError=precise ? (p.exclusive && q.exclusive ? 3.0 : 2.5) : 2.0
            let fastContinuation=age==1 && d<=0.15 && max(p.error,q.error)<=fastError
            if (d>normalLimit && !fastContinuation) || (age>1 && q.error>5) {
                candidates[i]=nil
            } else { last=i }
        }
    }
    var points:[MaskPoint]=[],gaps:[LostSpan]=[]
    var open:Double?
    for i in candidates.indices {
        // Use one source tick of conservative padding around missing samples.
        let t=i==0 ? seed.start : max(seed.start,Double(first+i)/60)
        guard t<seed.end else { break }
        let gap=(max(0,i-1)...min(candidates.count-1,i+1)).contains(where:{candidates[$0]==nil})
        if gap {
            if open==nil { open=t }
        } else if let q=candidates[i] {
            if let a=open { gaps.append(LostSpan(start:a,end:t)); open=nil }
            if points.count>=3, candidates.indices.contains(i-2),
               candidates[i-1]?.x==q.x,candidates[i-1]?.y==q.y,
               candidates[i-2]?.x==q.x,candidates[i-2]?.y==q.y,
               points[points.count-2].x==q.x,points[points.count-2].y==q.y {
                points.removeLast()
            }
            points.append(MaskPoint(t:t,x:q.x,y:q.y))
        }
    }
    if let a=open { gaps.append(LostSpan(start:a,end:seed.end)) }
    return buildTrack(seed:seed,points:points,gaps:gaps)
}
