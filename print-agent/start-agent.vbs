' Launch the NOVA POS print agent without a console window.
' The folder layout is: <root>\start-agent.vbs, <root>\node\node.exe, <root>\agent.js
' relay.js（可选）也一并拉起；它自己按 agent.config.json 的 relayEnabled 决定是否真正监听，
' 所以在客户端机器上装着不会占端口。
Option Explicit

Dim fso, shell, root, nodeExe, command
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

root = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = root

nodeExe = root & "\node\node.exe"
If Not fso.FileExists(nodeExe) Then
  ' Development fallback: Node installed globally and available on PATH.
  nodeExe = "node.exe"
End If

command = """" & nodeExe & """ agent.js"
shell.Run command, 0, False

If fso.FileExists(root & "\relay.js") Then
  shell.Run """" & nodeExe & """ relay.js", 0, False
End If
