# Body of pptlive. Not run as a file (the execution policy blocks that): ps-run sends it with
# $ARGS_B64 (base64 JSON arguments) prefixed.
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
function Get-FormatKey($f) { "$($f.font)|$($f.size)|$($f.bold)|$($f.italic)|$($f.underline)|$($f.superscript)|$($f.subscript)|$($f.baselineOffset)|$($f.color)" }

try {
  switch ($a.verb) {
    'list' {
      [ordered]@{ fullName = $deck.FullName; readOnly = [bool]$deck.ReadOnly; saved = [bool]$deck.Saved
                  slides = $deck.Slides.Count } | ConvertTo-Json
    }
    'read' {
      if (-not $a.slideId) {
        $titles = New-Object System.Collections.ArrayList
        foreach ($s in $deck.Slides) {
          $t = $null
          if ($s.Shapes.HasTitle) { $t = $s.Shapes.Title.TextFrame.TextRange.Text }
          [void]$titles.Add([ordered]@{ index = $s.SlideIndex; slideId = $s.SlideID; title = $t })
        }
        ConvertTo-Json -InputObject $titles.ToArray()
      } else {
        $slide = Get-Slide $a.slideId
        $shapes = New-Object System.Collections.ArrayList
        foreach ($sh in $slide.Shapes) {
          $o = [ordered]@{ id = $sh.Id; name = $sh.Name; type = $sh.Type; left = $sh.Left; top = $sh.Top; width = $sh.Width; height = $sh.Height }
          if ($sh.HasTextFrame -and $sh.TextFrame.HasText) { $o['text'] = $sh.TextFrame.TextRange.Text; $o['runs'] = Get-Runs $sh }
          [void]$shapes.Add($o)
        }
        [ordered]@{ index = $slide.SlideIndex; slideId = $slide.SlideID; animations = $slide.TimeLine.MainSequence.Count
                    comments = $slide.Comments.Count; shapes = $shapes } | ConvertTo-Json -Depth 8
      }
    }
    'export' {
      $slide = Get-Slide $a.slideId
      $height = [int](1600 * $deck.PageSetup.SlideHeight / $deck.PageSetup.SlideWidth)
      $slide.Export($a.out, 'PNG', 1600, $height)   # pptlive's temporary file; pptlive reports the final path
    }
    'replace' {
      if ($deck.ReadOnly) { Fail 4 'presentation is read-only' }
      if (-not $a.find) { Fail 4 'find text is required' }
      if ($a.find -match "[`r`n`v]") { Fail 4 'find text must be within one line' }
      if (-not $a.replace) { Fail 4 'replacement text is required; delete text by hand in PowerPoint' }
      if ($a.replace -match "[`r`n`v]") { Fail 4 'replacement text must not contain a line break (it would start a new paragraph)' }
      $slide = Get-Slide $a.slideId
      $shape = Get-Shape $slide $a.shapeId
      if (-not ($shape.HasTextFrame -and $shape.TextFrame.HasText)) { Fail 4 'shape has no text' }
      $tr = $shape.TextFrame.TextRange
      $before = $tr.Text
      $index = $before.IndexOf($a.find, [StringComparison]::Ordinal)
      if ($index -lt 0) { Fail 4 'find text does not occur in the shape (case-sensitive)' }
      # Search again from the next character so overlapping occurrences ('ana' in 'banana') count.
      if ($before.IndexOf($a.find, $index + 1, [StringComparison]::Ordinal) -ge 0) {
        Fail 4 'find text occurs more than once in the shape, counting overlaps; it must occur exactly once (case-sensitive)'
      }
      $hit = $tr.Find($a.find, 0, -1, 0)
      if ($null -eq $hit -or $hit.Start -ne ($index + 1)) { Fail 4 'PowerPoint finds the text at a different position than a plain search; not editing' }

      # Replacing text that spans runs gives all of it the first run's formatting, and replacing
      # inside a hyperlinked run drops the hyperlink.
      $start = $index + 1; $end = $index + $a.find.Length
      $keys = @{}
      $n = $tr.Runs().Count
      for ($i = 1; $i -le $n; $i++) {
        $f = Get-RunFormat $shape $i
        if (($f.start -le $end) -and (($f.start + $f.length - 1) -ge $start)) {
          if ($f.link -or $f.hoverLink -or $f.clickAction -or $f.hoverAction) {
            Fail 4 "the match overlaps text with a hyperlink or click/mouse-over action ('$($f.text)'); editing it drops that. Edit it by hand in PowerPoint."
          }
          $keys[(Get-FormatKey $f)] = $true
        }
      }
      if ($keys.Count -gt 1) { Fail 4 'the match spans runs with different formatting; the new text would take the first run''s formatting. Edit it by hand in PowerPoint.' }

      $expected = $before.Replace($a.find, $a.replace)
      if ($a.testCorrupt -eq 'postcheck') { $expected += '!' }   # selftest only: forces the post-check to fail
      $runsBefore = Get-Runs $shape
      # selftest only: simulates a co-author's edit after the checks, so Replace finds nothing.
      if ($a.testCorrupt -eq 'race') { $shape.TextFrame.TextRange.Characters($index + 1, 1).Text = 'S' }
      # Keep the result in script scope: returning a TextRange from a function can hang PowerShell, and
      # reading its position in the same retried block could repeat the Replace.
      $null = Invoke-Com { $script:replaced = $tr.Replace($a.find, $a.replace, 0, -1, 0) }
      $replacedAt = Invoke-Com { if ($null -eq $script:replaced) { 0 } else { $script:replaced.Start } }
      $tr = $shape.TextFrame.TextRange
      if ($tr.Text -cne $expected) {
        $got = $tr.Text
        # Revert only if Replace wrote at the matched position and its text is still there, else we
        # would overwrite a co-author's edit. Check the plain string first (Characters() clamps its
        # start), then write with a case-sensitive Replace bounded to that range, which changes nothing
        # if the text there changed in between.
        try {
          $wrote = Invoke-Com {
            $now = $shape.TextFrame.TextRange.Text
            $intact = $replacedAt -eq $index + 1 -and $now.Length -ge $index + $a.replace.Length -and
                    [string]::CompareOrdinal($now, $index, $a.replace, 0, $a.replace.Length) -eq 0
            $intact -and $null -ne $shape.TextFrame.TextRange.Characters($index + 1, $a.replace.Length).Replace($a.replace, $a.find, 0, -1, 0)
          }
          $reverted = if (-not $wrote) { 'not attempted: the replacement is not where it was expected' }
                      elseif ($shape.TextFrame.TextRange.Text -ceq $before) { 'reverted' }
                      else { 'revert did not restore the original' }
        } catch { $reverted = "revert failed: $($_.Exception.Message)" }
        Fail 5 "post-check failed: text was '$got', expected '$expected'. $reverted; text is now '$($shape.TextFrame.TextRange.Text)' (original '$before'). Inspect the slide."
      }
      [ordered]@{ before = $before; after = $tr.Text; runsBefore = $runsBefore; runsAfter = (Get-Runs $shape) } | ConvertTo-Json -Depth 8
    }
    default { Fail 1 "unknown verb '$($a.verb)'" }
  }
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
