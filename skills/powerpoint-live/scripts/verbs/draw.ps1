# pptlive draw: the shapes a JSON spec describes, onto one slide in one run, each named by the spec and
# tagged so undraw can tell them from shapes draw did not make. Runs after pptlive.ps1 (see there).
$boxTypes = @{ rect = 1; roundrect = 5; oval = 9; text = $null }   # AutoShapeType; text is a text box
$keys = @{ box = @('type', 'name', 'x', 'y', 'w', 'h', 'fill', 'line', 'lineWidth', 'spacing', 'margins', 'runs')
           line = @('type', 'name', 'from', 'to', 'line', 'lineWidth') }
# ConvertFrom-Json gives [decimal] for fractional numbers in PowerShell 5.1, which COM rejects where it
# wants a Single, so every number is cast to [single] before it reaches COM.
function Test-Number($v) { $v -is [int] -or $v -is [long] -or $v -is [decimal] -or $v -is [double] }
function Test-Colour($v) { $v -is [string] -and $v -match '\A[0-9A-Fa-f]{6}\z' }
# RRGGBB to COM's integer, which has red in the low byte (the reverse of Get-Hex).
function ConvertFrom-Hex($hex) {
  $n = [Convert]::ToInt32($hex, 16)
  (($n -shr 16) -band 255) + ($n -band 0xFF00) + (($n -band 255) -shl 16)
}
function Has($o, $key) { $null -ne $o.PSObject.Properties[$key] }
# A JSON object from ConvertFrom-Json. Not [pscustomobject]: that is [psobject], which most values pass.
$object = [System.Management.Automation.PSCustomObject]

# Returns the first problem with shape $s, or $null.
function Get-SpecProblem($s, $taken) {
  if ($s -isnot $object) { return 'not a JSON object' }
  $kind = if ($s.type -in 'line', 'arrow') { 'line' } elseif ($s.type -is [string] -and $boxTypes.ContainsKey($s.type)) { 'box' } else { return "type must be rect, roundrect, oval, text, line or arrow" }
  foreach ($k in $s.PSObject.Properties.Name) { if ($k -cnotin $keys[$kind]) { return "unknown key '$k' for type $($s.type)" } }
  if (-not ($s.name -is [string] -and $s.name.Trim()) -or $s.name -match $lineBreak) { return 'name must be a non-empty one-line string' }
  if (-not $taken.Add($s.name.ToLowerInvariant())) { return "name '$($s.name)' is already on the slide or earlier in the spec (ignoring case)" }
  if ($kind -eq 'box') {
    foreach ($k in 'x', 'y', 'w', 'h') { if (-not (Test-Number $s.$k)) { return "$k must be a number" } }
    if ($s.w -le 0 -or $s.h -le 0) { return 'w and h must be above 0' }
  } else {
    foreach ($k in 'from', 'to') {
      $point = $s.$k
      if (-not ($point -is [array] -and $point.Count -eq 2 -and (Test-Number $point[0]) -and (Test-Number $point[1]))) { return "$k must be [x, y]" }
    }
  }
  foreach ($k in 'fill', 'line') { if ((Has $s $k) -and -not (Test-Colour $s.$k)) { return "$k must be RRGGBB" } }
  if ((Has $s 'lineWidth') -and -not ((Test-Number $s.lineWidth) -and $s.lineWidth -gt 0)) { return 'lineWidth must be a number above 0' }
  if ((Has $s 'spacing') -and -not (Test-Number $s.spacing)) { return 'spacing must be a number' }
  if (Has $s 'margins') {
    if ($s.margins -isnot $object) { return 'margins must be an object' }
    foreach ($p in $s.margins.PSObject.Properties) {
      if ($p.Name -cnotin 'left', 'top', 'right', 'bottom') { return "unknown margin '$($p.Name)'" }
      if (-not ((Test-Number $p.Value) -and $p.Value -ge 0)) { return "margin $($p.Name) must be a number of at least 0" }
    }
  }
  if (Has $s 'runs') {
    if (-not ($s.runs -is [array] -and $s.runs.Count)) { return 'runs must be a non-empty array' }
    for ($r = 1; $r -le $s.runs.Count; $r++) {
      $run = $s.runs[$r - 1]
      if ($run -isnot $object) { return "run $r is not a JSON object" }
      foreach ($k in $run.PSObject.Properties.Name) { if ($k -cnotin 'text', 'bold', 'italic', 'underline', 'size', 'color') { return "run ${r}: unknown key '$k'" } }
      # "\n" starts a paragraph; any other break (CR, line separator...) is refused so the text reads back as given.
      if (-not ($run.text -is [string] -and $run.text) -or ($run.text -replace "`n", '') -match $lineBreak) { return "run ${r}: text must be a non-empty string whose only line break is \n" }
      foreach ($k in 'bold', 'italic', 'underline') { if ((Has $run $k) -and $run.$k -isnot [bool]) { return "run ${r}: $k must be true or false" } }
      # PowerPoint's own limits, so a bad size is refused here rather than after shapes are drawn.
      if ((Has $run 'size') -and -not ((Test-Number $run.size) -and $run.size -ge 1 -and $run.size -le 4000)) { return "run ${r}: size must be a number from 1 to 4000" }
      if ((Has $run 'color') -and -not (Test-Colour $run.color)) { return "run ${r}: color must be RRGGBB" }
    }
  }
  $null
}

function Add-DrawShape($slide, $s) {
  if ($s.type -in 'line', 'arrow') {
    return $slide.Shapes.AddConnector(1, [single]$s.from[0], [single]$s.from[1], [single]$s.to[0], [single]$s.to[1])   # msoConnectorStraight
  }
  if ($s.type -eq 'text') { return $slide.Shapes.AddTextbox(1, [single]$s.x, [single]$s.y, [single]$s.w, [single]$s.h) }
  $slide.Shapes.AddShape($boxTypes[$s.type], [single]$s.x, [single]$s.y, [single]$s.w, [single]$s.h)
}

# Safe to repeat after a rejected call: every property is set outright and the text is rebuilt from empty.
# The inserted ranges are formatted here, never passed to a function (that hangs PowerShell 5.1), and
# nothing is returned.
function Format-DrawShape($sh, $s) {
  $box = $s.type -notin 'line', 'arrow'
  if (Has $s 'line') { $sh.Line.Visible = -1; $sh.Line.ForeColor.RGB = ConvertFrom-Hex $s.line }
  elseif ($box) { $sh.Line.Visible = 0 }   # a line or arrow keeps the theme's line, or it would not show
  if (Has $s 'lineWidth') { $sh.Line.Weight = [single]$s.lineWidth }
  if ($s.type -eq 'arrow') { $sh.Line.EndArrowheadStyle = 2 }   # msoArrowheadTriangle, at `to`
  if (-not $box) { return }
  if (Has $s 'fill') { $sh.Fill.Visible = -1; $sh.Fill.Solid(); $sh.Fill.ForeColor.RGB = ConvertFrom-Hex $s.fill } else { $sh.Fill.Visible = 0 }
  $tf = $sh.TextFrame
  # A text box, or any box whose deck's default shape fits itself to its text, would resize to its text:
  # AutoSize off, then w and h set again.
  $tf.AutoSize = 0; $tf.WordWrap = -1; $sh.Width = [single]$s.w; $sh.Height = [single]$s.h
  if (Has $s 'margins') {
    $m = $s.margins
    if (Has $m 'left') { $tf.MarginLeft = [single]$m.left }
    if (Has $m 'top') { $tf.MarginTop = [single]$m.top }
    if (Has $m 'right') { $tf.MarginRight = [single]$m.right }
    if (Has $m 'bottom') { $tf.MarginBottom = [single]$m.bottom }
  }
  if (Has $s 'runs') {
    $tf.TextRange.Text = ''
    # A run without size or color takes the previous run's, set explicitly so a new paragraph cannot
    # bring other defaults; before any is given, the shape's own default applies.
    $size = $null; $color = $null
    foreach ($run in $s.runs) {
      $range = $tf.TextRange.InsertAfter(($run.text -replace "`n", "`r"))
      $range.Font.Bold = $(if ($run.bold) { -1 } else { 0 })
      $range.Font.Italic = $(if ($run.italic) { -1 } else { 0 })
      $range.Font.Underline = $(if ($run.underline) { -1 } else { 0 })
      if (Has $run 'size') { $size = [single]$run.size }
      if ($null -ne $size) { $range.Font.Size = $size }
      if (Has $run 'color') { $color = ConvertFrom-Hex $run.color }
      if ($null -ne $color) { $range.Font.Color.RGB = $color }
    }
  }
  # After the text, so it covers all of it (TextFrame2: TextFrame has no character spacing).
  if (Has $s 'spacing') { $sh.TextFrame2.TextRange.Font.Spacing = [single]$s.spacing }
}

try {
  if ($deck.ReadOnly) { Fail 4 'presentation is read-only' }
  $slide = Get-Slide $a.slideId
  $slideId = $slide.SlideID
  $shapes = @($a.spec.shapes)
  # Every shape is checked before any is added.
  $taken = New-Object 'System.Collections.Generic.HashSet[string]'
  foreach ($sh in $slide.Shapes) { [void]$taken.Add("$($sh.Name)".ToLowerInvariant()) }
  for ($k = 1; $k -le $shapes.Count; $k++) {
    $problem = Get-SpecProblem $shapes[$k - 1] $taken
    if ($problem) { Fail 4 "shape $k$(if ($shapes[$k - 1].name -is [string]) { " ($($shapes[$k - 1].name))" }): $problem; nothing was drawn" }
  }

  $drawn = New-Object System.Collections.ArrayList
  $report = [ordered]@{ drawId = $a.drawId; slideId = $slideId; shapes = $drawn }
  try {
    for ($k = 1; $k -le $shapes.Count; $k++) {
      $s = $shapes[$k - 1]
      # Add, tag and format are retried apart, so a retry after a rejected call never adds the shape twice.
      $null = Invoke-Com { $script:added = Add-DrawShape $slide $s }
      # Reported from here on, even if its id cannot be read.
      $entry = [ordered]@{ name = $s.name; id = $null; tagged = $false }
      [void]$drawn.Add($entry)
      $entry.id = Invoke-Com { $script:added.Id }
      # selftest only: fail between the second shape's add and its tag.
      if ($a.testCorrupt -eq 'fail' -and $k -eq 2) { throw 'simulated failure before tagging' }
      Invoke-Com { $script:added.Tags.Add('PPTLIVE_DRAW', "$($a.drawId)/$slideId/$($entry.id)") }
      $entry.tagged = $true
      Invoke-Com { $script:added.Name = $s.name }
      Invoke-Com { Format-DrawShape $script:added $s }
    }
  } catch {
    $untagged = @($drawn | Where-Object { -not $_.tagged } | ForEach-Object { if ($null -ne $_.id) { $_.id } else { "(id not read, named $($_.name) in the spec but not on the slide)" } })
    Fail 5 ("drew $($drawn.Count) of $($shapes.Count) shapes, then shape $k ($($s.name)) failed: $($_.Exception.Message). " +
      "Nothing was removed: undraw --draw-id $($a.drawId) removes the tagged ones$(if ($untagged) { "; shape $($untagged -join ', ') is untagged, so the owner deletes it by hand" }). " +
      ($report | ConvertTo-Json -Depth 4 -Compress))
  }
  $report | ConvertTo-Json -Depth 4 -Compress
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
