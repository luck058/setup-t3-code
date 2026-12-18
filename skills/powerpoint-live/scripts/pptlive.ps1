# Shared start of every pptlive verb: attaches to PowerPoint, finds the deck and defines the helpers.
# Not run as a file (the execution policy blocks that): ps-run sends it with $ARGS_B64 (base64 JSON
# arguments) prefixed and verbs/<verb>.ps1 appended, so each command stays under the command-line limit.
if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') {
  [Console]::Error.WriteLine("pptlive: PowerShell is in $($ExecutionContext.SessionState.LanguageMode) mode; COM calls are blocked"); exit 2
}
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$a = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($ARGS_B64)) | ConvertFrom-Json

function Fail($code, $msg) { [Console]::Error.WriteLine("pptlive: $msg"); exit $code }

# PowerPoint rejects calls (RPC_E_CALL_REJECTED) while the user is typing in a text box or has a
# dialog open; a rejected call did not run, so retrying it is safe.
function Test-Busy($exception) {
  while ($exception) { if ($exception.HResult -eq -2147418111) { return $true }; $exception = $exception.InnerException }
  $false
}
function Invoke-Com([scriptblock]$Block) {
  for ($i = 1; $i -le 5; $i++) {
    try { return (& $Block) }
    catch { if ($i -lt 5 -and (Test-Busy $_.Exception)) { Start-Sleep -Seconds 1 } else { throw } }
  }
}

try { $app = [Runtime.InteropServices.Marshal]::GetActiveObject('PowerPoint.Application') }
catch { Fail 2 "cannot attach to a running PowerPoint (not running, or running with a different elevation): $($_.Exception.Message)" }

if (-not $a.deck) { Fail 3 'deck filter is required' }
$found = @($app.Presentations | Where-Object { $_.FullName.IndexOf($a.deck, [StringComparison]::OrdinalIgnoreCase) -ge 0 })
if ($found.Count -eq 0) { Fail 3 "no open presentation matches '$($a.deck)' (not open, or open in Protected View)" }
if ($found.Count -gt 1) { Fail 3 "'$($a.deck)' matches $($found.Count) presentations; use a longer filter" }
$deck = $found[0]

# Take the shape and a run index, never the run itself: passing a TextRange COM object as a
# function argument hangs PowerShell 5.1.
function Get-RunFormat($shape, $i) {
  $run = $shape.TextFrame.TextRange.Runs($i)
  [ordered]@{ start = $run.Start; length = $run.Length; text = $run.Text; font = $run.Font.Name; size = $run.Font.Size
              bold = [bool]$run.Font.Bold; italic = [bool]$run.Font.Italic; underline = [bool]$run.Font.Underline
              superscript = [bool]$run.Font.Superscript; subscript = [bool]$run.Font.Subscript
              baselineOffset = $run.Font.BaselineOffset; color = $run.Font.Color.RGB
              link = ($run.ActionSettings(1).Hyperlink.Address + $run.ActionSettings(1).Hyperlink.SubAddress)
              hoverLink = ($run.ActionSettings(2).Hyperlink.Address + $run.ActionSettings(2).Hyperlink.SubAddress)
              clickAction = $run.ActionSettings(1).Action; hoverAction = $run.ActionSettings(2).Action }
}
function Get-Runs($shape) {
  $out = New-Object System.Collections.ArrayList
  $n = $shape.TextFrame.TextRange.Runs().Count
  for ($i = 1; $i -le $n; $i++) { [void]$out.Add((Get-RunFormat $shape $i)) }
  , $out.ToArray()
}
function Get-Slide($id) {
  try { $deck.Slides.FindBySlideID([int]$id) } catch { Fail 3 "no slide with SlideID $id" }
}
function Get-Shape($slide, $id) {
  $s = @($slide.Shapes | Where-Object { $_.Id -eq [int]$id })
  if ($s.Count -ne 1) { Fail 3 "no top-level shape with Id $id on that slide" }
  $s[0]
}
# PowerPoint's paragraph and line breaks, plus Unicode next-line, line and paragraph separators.
$lineBreak = '[\r\n\v\u0085\u2028\u2029]'
function Get-FormatKey($f) { "$($f.font)|$($f.size)|$($f.bold)|$($f.italic)|$($f.underline)|$($f.superscript)|$($f.subscript)|$($f.baselineOffset)|$($f.color)" }
