import AppKit
import CoreImage
let code = CIFilter(name:"CIQRCodeGenerator")!
code.setValue(readLine()!.data(using:.utf8)!, forKey:"inputMessage")
let im = code.outputImage!.transformed(by:CGAffineTransform(scaleX:8,y:8))
try CIContext().writePNGRepresentation(of:im,to:URL(fileURLWithPath:"../../work/code.png"),format:.RGBA8,colorSpace:CGColorSpaceCreateDeviceRGB())
