# pptlive export: one slide to a PNG at the path pptlive gives, or with --all every slide to slide-<id>.png
# in the directory pptlive gives, listing them. Runs after pptlive.ps1 (see there).
try {
  $height = [int](1600 * $deck.PageSetup.SlideHeight / $deck.PageSetup.SlideWidth)
  if ($a.all) {
    $done = New-Object System.Collections.ArrayList
    $slides = $deck.Slides
    if ($null -eq $slides) { Fail 1 'could not read the slides' }   # not an empty deck
    foreach ($s in $slides) {
      $id = $s.SlideID
      try { $s.Export((Join-Path $a.out "slide-$id.png"), 'PNG', 1600, $height) }
      catch { Fail 1 "exporting slide $id failed: $($_.Exception.Message)" }
      [void]$done.Add([ordered]@{ index = $s.SlideIndex; slideId = $id })
    }
    ConvertTo-Json -Compress -InputObject $done.ToArray()   # pptlive checks the files and adds their final paths
  } else {
    $slide = Get-Slide $a.slideId
    $slide.Export($a.out, 'PNG', 1600, $height)   # pptlive's temporary file; pptlive reports the final path
  }
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
