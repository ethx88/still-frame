import Foundation

struct TrackingFailure: LocalizedError {
    let message: String
    init(_ message: String) { self.message = message }
    var errorDescription: String? { message }
}

struct MaskSeed: Codable {
    static let maxSeconds = 99.0
    let start: Double
    let end: Double
    let x: Double
    let y: Double
    let width: Double
    let height: Double
    let anchor: Double?

    var reference: Double { anchor ?? start }

    func validate() throws {
        guard [start, end, x, y, width, height, reference].allSatisfy(\.isFinite),
              start >= 0, end > start, end-start <= Self.maxSeconds,
              reference >= start, reference < end,
              x >= 0, y >= 0, width > 0, height > 0,
              x + width <= 1 + 1e-9, y + height <= 1 + 1e-9
        else { throw TrackingFailure("Choose a rectangle and reference inside a mask of up to 99 seconds.") }
    }
}

struct MaskPoint: Codable, Equatable {
    let t: Double
    let x: Double
    let y: Double
}

struct LostSpan: Codable, Equatable {
    let start: Double
    let end: Double
}

struct MaskTrack: Codable {
    let keyframes: [MaskPoint]
    let lost: [LostSpan]
}

struct MaskBox: Equatable {
    let x: Double
    let y: Double
    let w: Double
    let h: Double

    /// Stillframe is top-left; Vision normalized bounding boxes are bottom-left.
    var visionY: Double { 1-y-h }

    static func fromVision(x: Double, y: Double, w: Double, h: Double) -> Self {
        Self(x: x, y: 1-y-h, w: w, h: h)
    }
}

func acceptedBox(_ candidate: MaskBox, previous: MaskBox, seed: MaskSeed, confidence: Double, signature: Double) -> MaskBox? {
    guard [candidate.x, candidate.y, candidate.w, candidate.h, confidence, signature].allSatisfy(\.isFinite),
          confidence >= 0.75, signature >= 0.83,
          candidate.w >= seed.width*0.86, candidate.w <= seed.width*1.14,
          candidate.h >= seed.height*0.86, candidate.h <= seed.height*1.14 else { return nil }
    let x = candidate.x + (candidate.w-seed.width)/2
    let y = candidate.y + (candidate.h-seed.height)/2
    guard x >= -1e-6, y >= -1e-6, x+seed.width <= 1+1e-6, y+seed.height <= 1+1e-6,
          abs(x-previous.x) <= min(0.09, max(0.035, seed.width*0.45)),
          abs(y-previous.y) <= min(0.09, max(0.035, seed.height*0.45)) else { return nil }
    return MaskBox(x:max(0,min(1-seed.width,x)), y:max(0,min(1-seed.height,y)), w:seed.width, h:seed.height)
}

func patchScore(reference: [Double], observed: [Double]) -> Double {
    guard reference.count == observed.count, reference.count >= 16,
          reference.allSatisfy(\.isFinite), observed.allSatisfy(\.isFinite) else { return -1 }
    let count = Double(reference.count)
    let meanR = reference.reduce(0,+)/count, meanO = observed.reduce(0,+)/count
    var covariance = 0.0, vr = 0.0, vo = 0.0, absolute = 0.0, large = 0.0
    for (r,o) in zip(reference,observed) {
        let a=r-meanR, b=o-meanO
        covariance += a*b; vr += a*a; vo += b*b
        absolute += abs(r-o)
        if abs(r-o)>48 { large += 1 }
    }
    guard vr/count >= 64, vo/count >= 64, absolute/count <= 16, large/count <= 0.09 else { return -1 }
    return covariance/sqrt(vr*vo)
}

func buildTrack(seed: MaskSeed, points: [MaskPoint], gaps: [LostSpan]) -> MaskTrack {
    let ordered = points
        .filter { $0.t.isFinite && $0.t >= seed.start && $0.t <= seed.end &&
                  $0.x.isFinite && $0.y.isFinite && $0.x >= 0 && $0.y >= 0 &&
                  $0.x+seed.width <= 1+1e-9 && $0.y+seed.height <= 1+1e-9 }
        .sorted { $0.t < $1.t }
    var distinct: [MaskPoint] = []
    for point in ordered where distinct.last.map({point.t - $0.t > 1e-7}) ?? true {
        distinct.append(point)
    }
    let lostFilter = gaps
        .filter { $0.start.isFinite && $0.end.isFinite }
        .map { LostSpan(start:max(seed.start,$0.start),end:min(seed.end,$0.end)) }
        .filter { $0.end > $0.start }
        .sorted { $0.start < $1.start }
    var merged: [LostSpan] = []
    for gap in lostFilter {
        if let old = merged.last, gap.start <= old.end + 1e-7 {
            merged[merged.count-1] = LostSpan(start:old.start,end:max(old.end,gap.end))
        } else { merged.append(gap) }
    }
    guard !distinct.isEmpty, distinct.count <= 6000, merged.count <= 3000 else {
        return MaskTrack(keyframes:[],lost:[LostSpan(start:seed.start,end:seed.end)])
    }
    return MaskTrack(keyframes:distinct,lost:merged)
}
