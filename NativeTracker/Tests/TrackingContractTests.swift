import Foundation

@main struct Tests {
    static func main() throws {
        let seed = MaskSeed(start:0,end:2,x:0.2,y:0.3,width:0.2,height:0.1,anchor:1)
        try seed.validate()
        let box = MaskBox(x:0.2,y:0.3,w:0.2,h:0.1)
        let flipped=MaskBox.fromVision(x:box.x,y:box.visionY,w:box.w,h:box.h)
        precondition(abs(flipped.y-box.y)<1e-12)
        precondition(acceptedBox(box,previous:box,seed:seed,confidence:0.9,signature:0.9)==box)
        precondition(acceptedBox(box,previous:box,seed:seed,confidence:0.5,signature:1)==nil)
        precondition(acceptedBox(box,previous:box,seed:seed,confidence:1,signature:0.3)==nil)
        precondition(acceptedBox(.init(x:0.7,y:0.7,w:0.2,h:0.1),previous:box,seed:seed,confidence:1,signature:1)==nil)
        precondition(acceptedBox(.init(x:0.2,y:0.3,w:0.24,h:0.1),previous:box,seed:seed,confidence:1,signature:1)==nil)
        let patch = (0..<64).map { Double($0*3) }
        precondition(abs(patchScore(reference:patch,observed:patch)-1)<1e-9)
        precondition(patchScore(reference:patch,observed:patch.map{255-$0})<0)
        precondition(patchScore(reference:patch,observed:[Double](repeating:80,count:64))<0)
        let p=MaskPoint(t:1,x:0.2,y:0.3)
        let t=buildTrack(seed:seed,points:[p,p],gaps:[.init(start:-1,end:0.4),.init(start:0.4,end:0.8),.init(start:1.2,end:3)])
        precondition(t.keyframes==[p])
        precondition(t.lost==[.init(start:0,end:0.8),.init(start:1.2,end:2)])
        precondition(buildTrack(seed:seed,points:[],gaps:[]).lost==[.init(start:0,end:2)])
        let invalid=MaskSeed(start:0,end:2,x:0.2,y:0.3,width:0.2,height:0.1,anchor:2)
        do { try invalid.validate(); preconditionFailure("invalid anchor accepted") } catch is TrackingFailure {}
        print("Native tracker contract passed: validation, coordinates, drift rejection and loss merging")
    }
}
