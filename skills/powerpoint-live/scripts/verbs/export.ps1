# pptlive export: one slide to a PNG at the path pptlive gives. Runs after pptlive.ps1 (see there).
try {
  $slide = Get-Slide $a.slideId
  $height = [int](1600 * $deck.PageSetup.SlideHeight / $deck.PageSetup.SlideWidth)
  $slide.Export($a.out, 'PNG', 1600, $height)   # pptlive's temporary file; pptlive reports the final path
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
