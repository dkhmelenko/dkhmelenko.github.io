// Run on macOS: swift scripts/render_social_preview.swift
// This renders the site's text and colours into a shareable PNG without extra dependencies.
import AppKit

let output = CommandLine.arguments.dropFirst().first ?? "img/social-preview.png"
let canvas = NSBitmapImageRep(
    bitmapDataPlanes: nil, pixelsWide: 1200, pixelsHigh: 630,
    bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true,
    isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0
)!
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: canvas)

func colour(_ red: CGFloat, _ green: CGFloat, _ blue: CGFloat) -> NSColor {
    NSColor(srgbRed: red / 255, green: green / 255, blue: blue / 255, alpha: 1)
}
let ink = colour(23, 38, 59)
let blue = colour(35, 85, 202)
colour(234, 241, 255).setFill()
NSBezierPath(rect: NSRect(x: 0, y: 0, width: 1200, height: 630)).fill()
NSColor.white.setFill()
NSBezierPath(roundedRect: NSRect(x: 40, y: 40, width: 1120, height: 550), xRadius: 24, yRadius: 24).fill()

func text(_ value: String, x: CGFloat, y: CGFloat, size: CGFloat, weight: NSFont.Weight, colour: NSColor) {
    (value as NSString).draw(at: NSPoint(x: x, y: y), withAttributes: [
        .font: NSFont.systemFont(ofSize: size, weight: weight),
        .foregroundColor: colour
    ])
}
text("SOFTWARE ENGINEER · TECH LEAD · AUTHOR", x: 88, y: 489, size: 20, weight: .semibold, colour: blue)
text("Dmytro Khmelenko", x: 84, y: 379, size: 68, weight: .bold, colour: ink)
text("Building reliable software.", x: 88, y: 267, size: 46, weight: .semibold, colour: ink)
text("Helping engineers grow.", x: 88, y: 207, size: 46, weight: .semibold, colour: blue)
text("dkhmelenko.com", x: 88, y: 102, size: 25, weight: .medium, colour: colour(83, 98, 119))

NSGraphicsContext.restoreGraphicsState()
try canvas.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: output))
print("Rendered \(output) (1200 × 630)")
