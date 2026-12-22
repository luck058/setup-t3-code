# pptlive reorder: the whole deck into a given slide order in one run, refusing if the deck's order is not
# the one the caller last read. Runs after pptlive.ps1 (see there).
try {
  if ($deck.ReadOnly) { Fail 4 'presentation is read-only' }
  if ($null -eq $a.order) { Fail 4 'give --order-file' }
  $before = @($a.order.orderBefore | ForEach-Object { [int]$_ })
  $want = @($a.order.orderAfter | ForEach-Object { [int]$_ })
  $distinct = @($before | Sort-Object -Unique)
  if ($distinct.Count -ne $before.Count -or $want.Count -ne $before.Count -or
      (@($want | Sort-Object -Unique) -join ',') -ne ($distinct -join ',')) {
    Fail 4 'orderAfter must list the slide ids of orderBefore, each once'
  }
  $orderBefore = Get-Order
  if (($orderBefore -join ',') -ne ($before -join ',')) {
    Fail 4 "the deck's order is now $($orderBefore -join ','), not orderBefore; read it again"
  }
  # Each pass puts the slide wanted at position $pos there; positions before it are already final, and
  # moving a slide forward from a later position leaves them in place. Not $i: Invoke-Com's loop counter.
  $moves = 0
  try {
    for ($pos = 1; $pos -le $want.Count; $pos++) {
      # Not Get-Slide: a slide deleted mid-run must reach the exit-5 report below, not exit 3.
      $slide = $deck.Slides.FindBySlideID($want[$pos - 1])
      if ($slide.SlideIndex -ne $pos) {
        $null = Invoke-Com { $slide.MoveTo($pos) }
        $moves++
      }
    }
    # selftest only: a co-author moves the last slide to the front just before the check below.
    if ($a.testCorrupt -eq 'race') { $deck.Slides.Item($deck.Slides.Count).MoveTo(1) }
    $problem = $null
  } catch { $problem = "a move failed ($($_.Exception.Message)); " }
  # Retried, so a busy PowerPoint cannot turn a partly done reorder into exit 1 without the report.
  $report = [ordered]@{ orderBefore = $orderBefore; orderAfter = @(Invoke-Com { Get-Order }); moves = $moves }
  if ($problem -or ($report.orderAfter -join ',') -ne ($want -join ',')) {
    Fail 5 "$($problem)slide order is not the expected $($want -join ','); not reverted, inspect the deck. $($report | ConvertTo-Json -Compress)"
  }
  $report | ConvertTo-Json -Compress
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
