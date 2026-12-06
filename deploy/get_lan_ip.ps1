# Prints the first usable LAN IPv4 address of this machine (for the multi-PC setup),
# or "localhost" when nothing usable is found.
# Kept as a separate file so post_install.bat does not need an escaped pipeline
# inside a for /f command (that construct silently returns nothing).

$addrs = @()
foreach ($i in (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue)) {
    $ip = $i.IPAddress
    if ($ip -like '127.*') { continue }
    if ($ip -like '169.254.*') { continue }
    $addrs += $ip
}

if ($addrs.Count -gt 0) { $addrs[0] } else { 'localhost' }