import AppKit
let a = CommandLine.arguments
let d = CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath: a[1]) as CFURL) as! [CTFontDescriptor]
let f = CTFontCreateWithFontDescriptor(d[0], 1000, nil)
let off = CTFontCreateCopyWithAttributes(f, 1000, nil, CTFontDescriptorCreateWithAttributes([kCTFontFeatureSettingsAttribute: [[kCTFontOpenTypeFeatureTag: "calt", kCTFontOpenTypeFeatureValue: 0]]] as CFDictionary))
func width(_ t: String, _ f: CTFont) -> Double { let u = Array(t.utf16); var s = 0.0
  for r in CTLineGetGlyphRuns(CTLineCreateWithAttributedString(NSAttributedString(string: t, attributes: [.font: f]))) as! [CTRun] { let n = CTRunGetGlyphCount(r); var v = [CGSize](repeating: .zero, count: n), x = [CFIndex](repeating: 0, count: n); CTRunGetAdvances(r, CFRange(), &v); CTRunGetStringIndices(r, CFRange(), &x)
    for i in 0..<n { s += u[x[i]] == 32 ? 250 : Double(v[i].width) } }; return s }
var bad = 0, n = 0
for l in try! String(contentsOfFile: a[2], encoding: .utf8).split(separator: "\n") { let p = l.split(separator: "\t").map(String.init); if p.count < 2 { continue }; n += 1; let x = width(p[0], f), y = width(p[1], off); if abs(x - y) > 70 { bad += 1; print(p[0], "|", p[1], Int(x), Int(y)) } }
print("\(n - bad)/\(n) as wide in Safari as plain French")
