// Stops macOS auto-mounting volumes on one disk (matched by exact size) while this runs. Usage: nomount BYTES SECONDS
import DiskArbitration
import Foundation
setvbuf(stdout, nil, _IOLBF, 0)
var want = Int64(CommandLine.arguments[1])!
let s = DASessionCreate(nil)!
DARegisterDiskMountApprovalCallback(s, nil, { disk, ctx in
    let want = ctx!.load(as: Int64.self)
    guard let whole = DADiskCopyWholeDisk(disk), let d = DADiskCopyDescription(whole) as? [String: Any],
          (d[kDADiskDescriptionMediaSizeKey as String] as? NSNumber)?.int64Value == want else { return nil }
    print("blocked mount of", DADiskGetBSDName(disk).map { String(cString: $0) } ?? "?")
    return Unmanaged.passRetained(DADissenterCreate(nil, DAReturn(kDAReturnNotPermitted), "VoidCloud is writing this disk" as CFString))
}, &want)
DASessionScheduleWithRunLoop(s, CFRunLoopGetMain(), CFRunLoopMode.defaultMode.rawValue)
print("ready"); CFRunLoopRunInMode(.defaultMode, Double(CommandLine.arguments[2])!, false)
