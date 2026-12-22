# pptlive replace: one or several substrings in one shape's text, with the guards SKILL.md lists, all
# checked before anything is written. Runs after pptlive.ps1 (see there).
try {
  if ($deck.ReadOnly) { Fail 4 'presentation is read-only' }
  # --pairs-file gives several pairs; --find-file and --replace-file give one. Messages name the pair
  # only for --pairs-file, so the one-pair form reads as before.
  $many = $null -ne $a.pairs
  # @() around the whole if: its output unwraps one pair into a bare object, which has no Count in PowerShell 5.1.
  $pairs = @(if ($many) { $a.pairs } else { [pscustomobject]@{ find = $a.find; replace = $a.replace } })
  function Label($k) { if ($many) { "pair ${k}: " } else { '' } }
  for ($k = 1; $k -le $pairs.Count; $k++) {
    $p = $pairs[$k - 1]
    if (-not $p.find) { Fail 4 "$(Label $k)find text is required" }
    if ($p.find -match $lineBreak) { Fail 4 "$(Label $k)find text must be within one line" }
    if (-not $p.replace) { Fail 4 "$(Label $k)replacement text is required; delete text by hand in PowerPoint" }
    if ($p.replace -match $lineBreak) { Fail 4 "$(Label $k)replacement text must not contain a line break (it would start a new paragraph)" }
  }
  $slide = Get-Slide $a.slideId
  $shape = Get-Shape $slide $a.shapeId
  if (-not ($shape.HasTextFrame -and $shape.TextFrame.HasText)) { Fail 4 'shape has no text' }
  $tr = $shape.TextFrame.TextRange
  $before = $tr.Text
  $runsBefore = Get-Runs $shape

  # Every pair is checked against the same snapshot before anything is written.
  $edits = for ($k = 1; $k -le $pairs.Count; $k++) {
    $find = $pairs[$k - 1].find
    $index = $before.IndexOf($find, [StringComparison]::Ordinal)
    if ($index -lt 0) { Fail 4 "$(Label $k)find text does not occur in the shape (case-sensitive)" }
    # Search again from the next character so overlapping occurrences ('ana' in 'banana') count.
    if ($before.IndexOf($find, $index + 1, [StringComparison]::Ordinal) -ge 0) {
      Fail 4 "$(Label $k)find text occurs more than once in the shape, counting overlaps; it must occur exactly once (case-sensitive)"
    }
    $hit = $tr.Find($find, 0, -1, 0)
    if ($null -eq $hit -or $hit.Start -ne ($index + 1)) { Fail 4 "$(Label $k)PowerPoint finds the text at a different position than a plain search; not editing" }
    # Replacing text that spans runs gives all of it the first run's formatting, and replacing
    # inside a hyperlinked run drops the hyperlink.
    $start = $index + 1; $end = $index + $find.Length
    $keys = @{}
    foreach ($f in $runsBefore) {
      if (($f.start -le $end) -and (($f.start + $f.length - 1) -ge $start)) {
        if ($f.link -or $f.hoverLink -or $f.clickAction -or $f.hoverAction) {
          Fail 4 "$(Label $k)the match overlaps text with a hyperlink or click/mouse-over action ('$($f.text)'); editing it drops that. Edit it by hand in PowerPoint."
        }
        $keys[(Get-FormatKey $f)] = $true
      }
    }
    if ($keys.Count -gt 1) { Fail 4 "$(Label $k)the match spans runs with different formatting; the new text would take the first run's formatting. Edit it by hand in PowerPoint." }
    [pscustomobject]@{ k = $k; index = $index; find = $find; replace = $pairs[$k - 1].replace }
  }
  $edits = @($edits | Sort-Object index)
  for ($j = 1; $j -lt $edits.Count; $j++) {
    if ($edits[$j].index -lt $edits[$j - 1].index + $edits[$j - 1].find.Length) {
      Fail 4 "pairs $($edits[$j - 1].k) and $($edits[$j].k) overlap in the shape's text; combine them into one pair"
    }
  }

  # Applied right to left, so each pair's match is still at its snapshot index when it is written.
  $expected = $before
  for ($j = $edits.Count - 1; $j -ge 0; $j--) {
    $e = $edits[$j]; $expected = $expected.Remove($e.index, $e.find.Length).Insert($e.index, $e.replace)
  }
  if ($a.testCorrupt -eq 'postcheck') { $expected += '!' }   # selftest only: forces the post-check to fail
  # selftest only: simulates a co-author's edit to the leftmost match after the checks.
  if ($a.testCorrupt -eq 'race') { $shape.TextFrame.TextRange.Characters($edits[0].index + 1, 1).Text = 'S' }
  # Holds $str at $at (0-based) in the shape's live text, compared as plain strings: Characters() clamps its start.
  function Test-At($at, $str) {
    $now = $shape.TextFrame.TextRange.Text
    $now.Length -ge $at + $str.Length -and [string]::CompareOrdinal($now, $at, $str, 0, $str.Length) -eq 0
  }
  # Each write is a case-sensitive Replace bounded to the match, made only if the match is still there,
  # so text that changed under the call is never overwritten; the range is exactly the match, so a
  # non-null result means it was written there. A pair that is not written ends the loop. The block
  # returns only a flag: returning a TextRange from a function can hang PowerShell.
  $applied = New-Object System.Collections.ArrayList
  $problem = ''
  try {
    for ($j = $edits.Count - 1; $j -ge 0; $j--) {
      $e = $edits[$j]
      $wrote = Invoke-Com {
        (Test-At $e.index $e.find) -and
          $null -ne $shape.TextFrame.TextRange.Characters($e.index + 1, $e.find.Length).Replace($e.find, $e.replace, 0, -1, 0)
      }
      if (-not $wrote) { break }
      [void]$applied.Add($e)
    }
  } catch {
    # Nothing written (PowerPoint busy, for example): exit 1 as any other error, so the caller can retry.
    if ($applied.Count -eq 0) { throw }
    $problem = "a write failed ($($_.Exception.Message)); "
  }

  $got = Invoke-Com { $shape.TextFrame.TextRange.Text }
  if ($problem -or -not [string]::Equals($got, $expected, [StringComparison]::Ordinal)) {
    # Revert only if the text up to the end of the rightmost write is exactly what this call's own writes
    # made of the snapshot: if anyone changed text before it, positions cannot be trusted and a revert
    # could overwrite their edit. A change after it moves nothing.
    $written = $before
    foreach ($e in $applied) { $written = $written.Remove($e.index, $e.find.Length).Insert($e.index, $e.replace) }
    $intact = $false
    if ($applied.Count) {
      $cut = $written.Length - ($before.Length - $applied[0].index - $applied[0].find.Length)   # $applied[0] is the rightmost
      $intact = $got.Length -ge $cut -and [string]::CompareOrdinal($got, 0, $written, 0, $cut) -eq 0
    }
    # Right to left, each pair at its index moved by the pairs written to its left, which this loop has
    # not reverted yet; each only where its replacement still is, in case the text changes meanwhile.
    $kept = New-Object System.Collections.ArrayList
    foreach ($e in $(if ($intact) { $applied })) {
      $at = $e.index
      foreach ($o in $applied) { if ($o.index -lt $e.index) { $at += $o.replace.Length - $o.find.Length } }
      try {
        $wrote = Invoke-Com {
          (Test-At $at $e.replace) -and
            $null -ne $shape.TextFrame.TextRange.Characters($at + 1, $e.replace.Length).Replace($e.replace, $e.find, 0, -1, 0)
        }
      } catch { $wrote = $false }
      if (-not $wrote) { [void]$kept.Add($e.k) }
    }
    try { $now = Invoke-Com { $shape.TextFrame.TextRange.Text } } catch { $now = "(not readable: $($_.Exception.Message))" }
    $reverted = if ($applied.Count -eq 0) { 'not attempted: nothing was written' }
                elseif (-not $intact) { 'not attempted: someone else changed the text during the edit, so this edit is left in place' }
                elseif ($kept.Count) { "not reverted for $(if ($many) { "pair(s) $($kept -join ', ')" } else { 'the replacement' }), as the text changed during the revert" }
                elseif ([string]::Equals($now, $before, [StringComparison]::Ordinal)) { 'reverted' }
                else { 'reverted, but the text differs from the original' }
    Fail 5 "$($problem)post-check failed: text was '$got', expected '$expected'. $reverted; text is now '$now' (original '$before'). Inspect the slide."
  }
  [ordered]@{ before = $before; after = $got; runsBefore = $runsBefore; runsAfter = (Get-Runs $shape) } | ConvertTo-Json -Depth 8 -Compress
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
