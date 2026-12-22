# Shared start of every pptlive verb: attaches to PowerPoint, finds the deck and defines the helpers.
# Not run as a file (the execution policy blocks that): ps-run runs it with verbs/<verb>.ps1 appended and
# $ARGS_B64 (base64 JSON arguments) set, after checking the language mode.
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

# COM gives colours as one integer with red in the low byte; draw and people use RRGGBB. $null stays $null,
# so an unreadable colour does not show as black.
function Get-Hex($rgb) {
  if ($null -eq $rgb) { return $null }
  '{0:X2}{1:X2}{2:X2}' -f ($rgb -band 255), (($rgb -shr 8) -band 255), (($rgb -shr 16) -band 255)
}

# Take the shape and a run index, never the run itself: passing a TextRange COM object as a
# function argument hangs PowerShell 5.1.
# Each sub-object is fetched once: every COM call costs about a millisecond, and reads list every run.
function Get-RunFormat($shape, $i) {
  $run = $shape.TextFrame.TextRange.Runs($i)
  $font = $run.Font; $click = $run.ActionSettings(1); $hover = $run.ActionSettings(2)
  $clickLink = $click.Hyperlink; $hoverLink = $hover.Hyperlink
  [ordered]@{ start = $run.Start; length = $run.Length; text = $run.Text; font = $font.Name; size = $font.Size
              bold = [bool]$font.Bold; italic = [bool]$font.Italic; underline = [bool]$font.Underline
              superscript = [bool]$font.Superscript; subscript = [bool]$font.Subscript
              baselineOffset = $font.BaselineOffset; color = (Get-Hex $font.Color.RGB)
              link = ($clickLink.Address + $clickLink.SubAddress); hoverLink = ($hoverLink.Address + $hoverLink.SubAddress)
              clickAction = $click.Action; hoverAction = $hover.Action }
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
function Get-Order { , @($deck.Slides | ForEach-Object { $_.SlideID }) }
function Get-Shape($slide, $id) {
  $s = @($slide.Shapes | Where-Object { $_.Id -eq [int]$id })
  if ($s.Count -ne 1) { Fail 3 "no top-level shape with Id $id on that slide" }
  $s[0]
}
# PowerPoint's paragraph and line breaks, form feed, and Unicode next-line, line and paragraph separators.
$lineBreak = '[\r\n\v\f\u0085\u2028\u2029]'
function Get-FormatKey($f) { "$($f.font)|$($f.size)|$($f.bold)|$($f.italic)|$($f.underline)|$($f.superscript)|$($f.subscript)|$($f.baselineOffset)|$($f.color)" }
