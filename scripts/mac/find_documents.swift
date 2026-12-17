// Spots photos of documents (paper, text, receipts, screens) with Apple's built-in picture classifier. Mac only.
// Gentle: processor only, one photo at a time (run it with taskpolicy -b). Resumes from CACHE. Built by documents.py.
//   docs CACHE.tsv [--labels]      stdin: image paths.   CACHE line: path<TAB>top 8 labels with confidence
//   --labels: print the top labels of each photo instead (for testing)
import Foundation
import ImageIO
import Vision

let cachePath = CommandLine.arguments[1], showLabels = CommandLine.arguments.contains("--labels")
var done = Set<String>()
if !showLabels, let t = try? String(contentsOfFile: cachePath, encoding: .utf8) {
    for l in t.split(separator: "\n") { if let p = l.split(separator: "\t").first { done.insert(String(p)) } }
}
let out = showLabels ? nil : FileHandle(forWritingAtPath: cachePath) ?? { FileManager.default.createFile(atPath: cachePath, contents: nil); return FileHandle(forWritingAtPath: cachePath)! }()
out?.seekToEndOfFile()
var n = 0
while let path = readLine() {
    if done.contains(path) { continue }
    autoreleasepool {
        guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
              let img = CGImageSourceCreateThumbnailAtIndex(src, 0, [kCGImageSourceCreateThumbnailFromImageAlways: true,
                  kCGImageSourceThumbnailMaxPixelSize: 360, kCGImageSourceCreateThumbnailWithTransform: true] as CFDictionary) else { return }
        let req = VNClassifyImageRequest()
        req.usesCPUOnly = true
        try? VNImageRequestHandler(cgImage: img, options: [:]).perform([req])
        let obs = (req.results as? [VNClassificationObservation] ?? []).sorted { $0.confidence > $1.confidence }
        if showLabels { print(path.split(separator: "/").suffix(2).joined(separator: "/") + "\t" + obs.prefix(5).map { "\($0.identifier):\(String(format: "%.2f", $0.confidence))" }.joined(separator: " ")); return }
        out?.write((path + "\t" + obs.prefix(8).map { "\($0.identifier):\(String(format: "%.2f", $0.confidence))" }.joined(separator: " ") + "\n").data(using: .utf8)!)
        n += 1
    }
}
