# pptlive add: one new slide directly after another, or at the front, with that slide's layout or
# another slide's. Runs after pptlive.ps1 (see there).
# Layout names can repeat across slide masters, so a layout is identified by its master's and its own index.
function Get-LayoutKey($slide) { $l = $slide.CustomLayout; "$($l.Design.Index)/$($l.Index)" }
try {
  if ($deck.ReadOnly) { Fail 4 'presentation is read-only' }
  if ([bool]$a.first -eq [bool]$a.afterSlideId) { Fail 4 'give exactly one of --after-slide-id and --first' }
  $orderBefore = Get-Order
  if (-not $a.first) { $anchor = Get-Slide $a.afterSlideId }
  # By default the layout comes from the anchor, or with --first from the first slide in the same
  # snapshot as the order, so a co-author's reorder in between cannot pass the check below.
  $layoutFrom = if ($a.layoutSlideId) { Get-Slide $a.layoutSlideId } elseif ($anchor) { $anchor } else { Get-Slide $orderBefore[0] }
  # Everything the report needs is read before the slide exists, so a failed read cannot hide it.
  $layout = $layoutFrom.CustomLayout
  $want = [ordered]@{ key = (Get-LayoutKey $layoutFrom); name = $layout.Name }
  $layoutFromId = $layoutFrom.SlideID
  $at = if ($a.first) { 0 } else { [array]::IndexOf($orderBefore, $anchor.SlideID) + 1 }
  # The anchor's position is read inside the retried block, so a reorder before the call is followed.
  $null = Invoke-Com { $script:added = $deck.Slides.AddSlide($(if ($a.first) { 1 } else { $anchor.SlideIndex + 1 }), $layout) }
  # The slide exists from here on: a failed read-back must not read as "retry", which would add a second one.
  $newId = $null
  try {
    $newId = Invoke-Com { $script:added.SlideID }
    $got = Invoke-Com { [ordered]@{ key = (Get-LayoutKey $script:added); name = $script:added.CustomLayout.Name } }
    $orderAfter = Get-Order
  } catch { Fail 5 "a slide ($(if ($newId) { "SlideID $newId" } else { id not read })) was added but could not be read back ($($_.Exception.Message)); do not retry. Read the deck to find it." }
  $expected = New-Object System.Collections.ArrayList
  $expected.AddRange($orderBefore)
  $expected.Insert($at, $newId)
  $report = [ordered]@{ slideId = $newId; layout = $got.name; layoutFromSlideId = $layoutFromId
                        orderBefore = $orderBefore; orderAfter = $orderAfter }
  if (($orderAfter -join ',') -ne ($expected -join ',') -or $got.key -ne $want.key) {
    Fail 5 "the new slide's position or layout is not as expected (order $($expected -join ','), layout '$($want.name)' at master/position $($want.key), got $($got.key)); nothing was removed, inspect the deck. $($report | ConvertTo-Json -Compress)"
  }
  $report | ConvertTo-Json -Compress
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
