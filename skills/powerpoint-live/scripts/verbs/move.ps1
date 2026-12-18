# pptlive move: one slide to directly after another, or to the front. Runs after pptlive.ps1 (see there).
function Get-Order { , @($deck.Slides | ForEach-Object { $_.SlideID }) }
try {
  if ($deck.ReadOnly) { Fail 4 'presentation is read-only' }
  if ([bool]$a.first -eq [bool]$a.afterSlideId) { Fail 4 'give exactly one of --after-slide-id and --first' }
  $slide = Get-Slide $a.slideId
  if (-not $a.first) {
    $anchor = Get-Slide $a.afterSlideId
    if ($anchor.SlideID -eq $slide.SlideID) { Fail 4 'a slide cannot move after itself' }
  }
  $orderBefore = Get-Order
  # Index and predecessor from the same snapshot as the order, so they agree with each other.
  $from = [array]::IndexOf($orderBefore, $slide.SlideID) + 1
  $previous = if ($from -gt 1) { $orderBefore[$from - 2] } else { $null }
  # The whole expected order, so a co-author's reorder during the move shows in the check below.
  $expected = New-Object System.Collections.ArrayList
  foreach ($id in $orderBefore) { if ($id -ne $slide.SlideID) { [void]$expected.Add($id) } }
  $at = if ($a.first) { 0 } else { $expected.IndexOf($anchor.SlideID) + 1 }
  $expected.Insert($at, $slide.SlideID)
  $moved = ($at + 1) -ne $from
  if ($moved) { $null = Invoke-Com { $slide.MoveTo($at + 1) } }
  $report = [ordered]@{ moved = $moved; slideId = $slide.SlideID; previousSlideId = $previous
                        orderBefore = $orderBefore; orderAfter = (Get-Order) }
  if (($report.orderAfter -join ',') -ne ($expected -join ',')) {
    Fail 5 "slide order after the move is not the expected $($expected -join ','); not reverted, inspect the deck. $($report | ConvertTo-Json -Compress)"
  }
  $report | ConvertTo-Json
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
