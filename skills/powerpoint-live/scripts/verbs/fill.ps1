# pptlive fill: text into one shape that has none, such as a new slide's empty title placeholder.
# Runs after pptlive.ps1 (see there).
try {
  if ($deck.ReadOnly) { Fail 4 'presentation is read-only' }
  if (-not $a.text) { Fail 4 'text is required' }
  if ($a.text -match $lineBreak) { Fail 4 'text must be one line' }
  $slide = Get-Slide $a.slideId
  $shape = Get-Shape $slide $a.shapeId
  if (-not $shape.HasTextFrame) { Fail 4 'shape cannot hold text' }
  # Checked inside the retried block: PowerPoint rejects calls while someone types, so the shape may
  # have gained text by the time a retry runs. COM cannot check and write in one call; InsertAfter
  # appends, so text typed in the moment between the two is kept and shows in the check below.
  # The returned TextRange is dropped inside the block: returning one from a function can hang PowerShell.
  Invoke-Com {
    if ($shape.TextFrame.HasText) { Fail 4 'shape already has text; change it with replace' }
    $null = $shape.TextFrame.TextRange.InsertAfter($a.text)
  }
  $after = $shape.TextFrame.TextRange.Text
  # Ordinal: PowerShell's -ceq treats some differently encoded characters as equal.
  if (-not [string]::Equals($after, $a.text, [StringComparison]::Ordinal)) {
    # JSON keeps paragraph breaks (CR), which ps-run strips from plain output.
    Fail 5 "text read back as $(ConvertTo-Json $after -Compress), expected $(ConvertTo-Json $a.text -Compress); nothing was removed, inspect the slide."
  }
  [ordered]@{ after = $after; runsAfter = (Get-Runs $shape) } | ConvertTo-Json -Depth 8 -Compress
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
