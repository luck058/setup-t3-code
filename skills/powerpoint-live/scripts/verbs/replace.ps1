# pptlive replace: one substring in one shape's text, with the guards SKILL.md lists. Runs after pptlive.ps1 (see there).
try {
  if ($deck.ReadOnly) { Fail 4 'presentation is read-only' }
  if (-not $a.find) { Fail 4 'find text is required' }
  if ($a.find -match $lineBreak) { Fail 4 'find text must be within one line' }
  if (-not $a.replace) { Fail 4 'replacement text is required; delete text by hand in PowerPoint' }
  if ($a.replace -match $lineBreak) { Fail 4 'replacement text must not contain a line break (it would start a new paragraph)' }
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
  [ordered]@{ before = $before; after = $tr.Text; runsBefore = $runsBefore; runsAfter = (Get-Runs $shape) } | ConvertTo-Json -Depth 8 -Compress
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
