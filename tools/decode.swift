import Foundation
import AVFoundation
import CoreVideo
import CryptoKit

// Decode via the platform movie demuxer. No reconstructed tracks or MOV writes.
let url = URL(fileURLWithPath:CommandLine.arguments[1])
let item = AVURLAsset(url:url)
guard let video = try await item.loadTracks(withMediaType:.video).first else { fatalError("no video track") }
let rate = try await video.load(.nominalFrameRate)
let size = try await video.load(.naturalSize)
let reader = try AVAssetReader(asset:item)
let settings = [kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange]
let out = AVAssetReaderTrackOutput(track:video,outputSettings:settings)
out.alwaysCopiesSampleData = false
reader.add(out)
guard reader.startReading() else { fatalError("could not start reader") }
var frames=0, unique = Set<String>(), sizes=Set<String>()
var first=Double.nan, last=Double.nan, increasing=true
var left=255, right=0
let flags=Array(CommandLine.arguments.dropFirst(2))
let chart=flags.contains("--chart")
var expected=[Int]()
if chart {
    guard flags.count == 2, flags[0] == "--chart" else {fatalError("expected --chart followed by optical indices")}
    let raw = try Data(contentsOf:URL(fileURLWithPath:flags[1]))
    expected = try JSONDecoder().decode([Int].self,from:raw)
}
var ptsErrors=0
var firstPTS: CMTime = .invalid
let target = 60000.0/1001.0
var markers=[Int](), borders=[[Int]](), badEdges=0
var badMarkers=0, maxStepError=0.0, maxWidthError=0
var slowMarkers=[Int](), badSlowMarkers=0
while let buf = out.copyNextSampleBuffer() {
    guard let b = CMSampleBufferGetImageBuffer(buf) else { fatalError("no decoded picture") }
    let pts=CMSampleBufferGetPresentationTimeStamp(buf)
    let stamp=pts.seconds
    if frames==0 { firstPTS=pts }
    let ideal = CMTime(value: Int64(frames)*1001, timescale: 60000)
    if CMTimeCompare(CMTimeSubtract(pts,firstPTS),ideal) != 0 {ptsErrors+=1}
    if frames == 0 { first=stamp } else {
        if stamp <= last { increasing=false }
        maxStepError=max(maxStepError,abs(stamp-last-1.0/(chart ? target : Double(rate))))
    }
    last=stamp
    let w=CVPixelBufferGetWidth(b),h=CVPixelBufferGetHeight(b)
    sizes.insert("\(w)x\(h)")
    CVPixelBufferLockBaseAddress(b,.readOnly)
    let row = CVPixelBufferGetBytesPerRowOfPlane(b,0)
    let p = CVPixelBufferGetBaseAddressOfPlane(b,0)!.assumingMemoryBound(to:UInt8.self)
    var hash=SHA256()
    for y in 0..<h {
        hash.update(bufferPointer:UnsafeRawBufferPointer(start:p+y*row,count:w))
    }
    for x in 0..<w {
        let v=Int(p[row*(h/2)+x])
        left=min(v,left)
        right=max(v,right)
    }
    if chart {
        guard w==3824 && h==1600 else { fatalError("chart dimensions") }
        let uv=CVPixelBufferGetBaseAddressOfPlane(b,1)!.assumingMemoryBound(to:UInt8.self)
        let uvrow=CVPixelBufferGetBytesPerRowOfPlane(b,1)
        func sample(_ x:Int,_ y:Int) -> [Int] {
            let i=(y/2)*uvrow+(x/2)*2
            return [Int(p[y*row+x]),Int(uv[i]),Int(uv[i+1])]
        }
        let l=sample(8,h/2), r=sample(w-8,h/2), t=sample(w/2,8), bottom=sample(w/2,h-8)
        if frames == 0 { borders=[l,r,t,bottom] }
        if l[2]<170 || r[1]<170 || t[1]>110 || t[2]>110 || bottom[1]>80 || bottom[0]<150 {badEdges+=1}
        var xs=[Int]()
        for x in 120..<(w-120) where p[(h/2)*row+x]>175 { xs.append(x) }
        let x=xs.first ?? -1000
        let index=Int((Double(x-192)/52).rounded())
        if !(0..<60).contains(index) || abs(x-192-index*52)>3 ||
            frames >= expected.count || expected[frames] % 60 != index { badMarkers+=1 }
        maxWidthError=max(maxWidthError,abs(xs.count-112))
        markers.append(index)
        let bar=(100..<3728).filter { p[124*row+$0]>175 }
        let firstX=bar.first ?? -1000
        let slowIndex=Int((Double(firstX-116)/6).rounded())
        if !(0..<600).contains(slowIndex) || abs(firstX-116-slowIndex*6)>2 ||
            abs(bar.count-16)>3 || slowIndex%60 != index ||
            frames >= expected.count || expected[frames] % 600 != slowIndex { badSlowMarkers+=1 }
        slowMarkers.append(slowIndex)
    }
    unique.insert(Data(hash.finalize()).base64EncodedString())
    CVPixelBufferUnlockBaseAddress(b,.readOnly)
    frames+=1
}
var report:[String:Any]=[
    "pts_mismatches_60000_1001":ptsErrors, "decoded":frames, "unique_luma":unique.count, "decoded_sizes":Array(sizes),
    "monotonic":increasing, "luma_span":[left,right], "first":first.isNaN ? -1:first,
    "last":last.isNaN ? -1:last, "track_fps":rate, "track_width":size.width,
    "track_height":size.height, "complete":reader.status == .completed,
    "reader_error":reader.error?.localizedDescription ?? "", "max_pts_step_error_s":maxStepError
]
if chart {
    report["marker_indices"]=markers
    report["bad_steps"]=badMarkers
    report["edge_errors"]=badEdges
    report["edge_yuv"]=borders
    report["max_marker_width_error"]=maxWidthError
    report["slow_indices"]=slowMarkers
    report["bad_slow_steps"]=badSlowMarkers
}
print(String(data:try JSONSerialization.data(withJSONObject:report,options:[.sortedKeys]),encoding:.utf8)!)
if reader.status != .completed || frames==0 || !increasing {exit(1)}
if chart && (badEdges != 0 || badMarkers != 0 || badSlowMarkers != 0 ||
    unique.count != frames || maxWidthError>4 || maxStepError>1e-8 || abs(Double(rate)-target)>0.001 ||
    expected.count != frames || ptsErrors != 0) { exit(2) }
