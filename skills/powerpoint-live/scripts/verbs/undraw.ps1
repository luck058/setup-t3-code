# pptlive undraw: deletes shapes that draw made, by draw id or one shape id. A shape counts only if its
# draw tag names this slide and its own id, so a copy of a drawn shape (which carries the tag) is never
# deleted. Runs after pptlive.ps1 (see there).
# The draw tag's parts, or $null if the shape has none. A tag that cannot be read (PowerPoint busy past
# the retries) throws, so it can never pass as "no tag" and leave a drawn shape behind.
function Get-DrawTag($sh) {
  $tag = Invoke-Com { $sh.Tags.Item('PPTLIVE_DRAW') }
  $parts = "$tag" -split '/'
  if ($parts.Count -eq 3) { [pscustomobject]@{ drawId = $parts[0]; slideId = $parts[1]; shapeId = $parts[2] } } else { $null }
}
try {
  if ($deck.ReadOnly) { Fail 4 'presentation is read-only' }
  if ([bool]$a.drawId -eq [bool]$a.shapeId) { Fail 4 'give exactly one of --draw-id and --shape-id' }
  $slide = Get-Slide $a.slideId
  $slideId = "$($slide.SlideID)"
  $targets = New-Object System.Collections.ArrayList
  $copies = New-Object System.Collections.ArrayList
  if ($a.shapeId) {
    $sh = Get-Shape $slide $a.shapeId
    $tag = Get-DrawTag $sh
    if (-not $tag) { Fail 4 "shape $($sh.Id) ($($sh.Name)) was not made by draw; only the owner deletes it, by hand" }
    if ($tag.slideId -ne $slideId -or $tag.shapeId -ne "$($sh.Id)") {
      Fail 4 "shape $($sh.Id) ($($sh.Name)) is a copy of shape $($tag.shapeId) on slide $($tag.slideId) that draw made, not a shape draw made; only the owner deletes it, by hand"
    }
    [void]$targets.Add($sh)
  } else {
    foreach ($sh in $slide.Shapes) {
      $tag = Get-DrawTag $sh
      # Ignoring case: PowerPoint may store tag values in upper case.
      if ($tag -and $tag.drawId -ieq $a.drawId) {
        if ($tag.slideId -eq $slideId -and $tag.shapeId -eq "$($sh.Id)") { [void]$targets.Add($sh) }
        else { [void]$copies.Add([ordered]@{ name = $sh.Name; id = $sh.Id }) }
      }
    }
    if (-not $targets.Count) { Fail 3 "no shape on that slide was drawn with draw id $($a.drawId)$(if ($copies.Count) { " (only copies of such shapes: $(($copies | ForEach-Object { $_.id }) -join ', '))" })" }
  }
  # Names and ids are read before any delete, so the report cannot fail halfway.
  $planned = @($targets | ForEach-Object { [ordered]@{ name = $_.Name; id = $_.Id } })
  $removed = New-Object System.Collections.ArrayList
  $report = [ordered]@{ slideId = $slide.SlideID; removed = $removed; copiesLeft = $copies.ToArray() }
  try {
    for ($n = 0; $n -lt $targets.Count; $n++) {
      # Not $i in the block: Invoke-Com's loop counter. A rejected call did not run, so a retry cannot delete twice.
      $null = Invoke-Com { $targets[$n].Delete() }
      [void]$removed.Add($planned[$n])
    }
  } catch {
    Fail 5 "removed $($removed.Count) of $($targets.Count) shapes, then failed: $($_.Exception.Message); inspect the slide. $($report | ConvertTo-Json -Depth 4 -Compress)"
  }
  $report | ConvertTo-Json -Depth 4 -Compress
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
