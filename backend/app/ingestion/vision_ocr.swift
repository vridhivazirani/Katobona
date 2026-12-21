import Foundation
import Vision
import AppKit

struct OCRBlock: Codable {
    let text: String
    let confidence: Float
    let x: Double
    let y: Double
    let width: Double
    let height: Double
}

struct OCRResult: Codable {
    let engine: String
    let observations: [OCRBlock]
    let full_text: String
    let avg_confidence: Double
    let low_confidence_count: Int
}

guard CommandLine.arguments.count > 1 else {
    fputs("Usage: vision_ocr <image_path>\n", stderr)
    exit(1)
}

let path = CommandLine.arguments[1]
guard let nsImage = NSImage(contentsOfFile: path),
      let cgImage = nsImage.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    fputs("Failed to load image: \(path)\n", stderr)
    exit(2)
}

let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.recognitionLanguages = ["ja-JP", "en-US"]
request.usesLanguageCorrection = true

let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
do {
    try handler.perform([request])
} catch {
    fputs("Vision OCR failed: \(error)\n", stderr)
    exit(3)
}

var blocks: [OCRBlock] = []
var totalConf: Double = 0.0
var lowConf = 0

if let results = request.results {
    // Sort top-to-bottom (Vision origin is bottom-left, so higher y is higher on page), then left-to-right
    let sorted = results.sorted { a, b in
        let ay = a.boundingBox.origin.y
        let by = b.boundingBox.origin.y
        if abs(ay - by) > 0.012 {
            return ay > by
        }
        return a.boundingBox.origin.x < b.boundingBox.origin.x
    }

    for obs in sorted {
        if let top = obs.topCandidates(1).first {
            let box = obs.boundingBox
            blocks.append(OCRBlock(
                text: top.string,
                confidence: top.confidence,
                x: Double(box.origin.x),
                y: Double(1.0 - box.origin.y - box.size.height),
                width: Double(box.size.width),
                height: Double(box.size.height)
            ))
            totalConf += Double(top.confidence)
            if top.confidence < 0.6 {
                lowConf += 1
            }
        }
    }
}

let avgConf = blocks.isEmpty ? 0.0 : totalConf / Double(blocks.count)
let fullText = blocks.map { $0.text }.joined(separator: "\n")
let output = OCRResult(
    engine: "apple_vision",
    observations: blocks,
    full_text: fullText,
    avg_confidence: avgConf,
    low_confidence_count: lowConf
)

let encoder = JSONEncoder()
encoder.outputFormatting = [.withoutEscapingSlashes]
if let data = try? encoder.encode(output), let jsonStr = String(data: data, encoding: .utf8) {
    print(jsonStr)
} else {
    exit(4)
}
