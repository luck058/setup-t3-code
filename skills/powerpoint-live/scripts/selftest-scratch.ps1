# Body for selftest: builds and removes the throwaway decks. Sent by ps-run with $ARGS_B64 prefixed.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$a = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($ARGS_B64)) | ConvertFrom-Json
$app = [Runtime.InteropServices.Marshal]::GetActiveObject('PowerPoint.Application')
$root = Join-Path $env:TEMP 'pptlive-selftest'

function Close-Selftest {
  foreach ($p in @($app.Presentations)) {
    if ($p.FullName.IndexOf('pptlive-selftest', [StringComparison]::OrdinalIgnoreCase) -ge 0) { $p.Saved = -1; $p.Close() }
  }
  if (Test-Path $root) { Remove-Item -Recurse -Force $root }
}

if ($a.action -eq 'setup') {
  Close-Selftest   # also clears presentations left open by a killed earlier run
  New-Item -ItemType Directory -Force $root | Out-Null
  $before = $app.Presentations.Count
  $p = $app.Presentations.Add(0)
  $slide = $p.Slides.AddSlide(1, $p.SlideMaster.CustomLayouts(7))
  $box = $slide.Shapes.AddTextbox(1, 50, 50, 600, 60)
  $emoji = [char]::ConvertFromUtf32(0x1F600)
  $tr = $box.TextFrame.TextRange
  $tr.Text = "Alpha Beta Gamma Delta $emoji Tail"
  $tr.Characters(7, 4).Font.Bold = -1
  $tr.Characters(7, 4).Font.Color.RGB = 255
  $tr.Characters(12, 5).Font.Italic = -1
  $tr.Characters(12, 5).ActionSettings(1).Hyperlink.Address = 'https://example.com/'
  $two = $slide.Shapes.AddTextbox(1, 50, 150, 600, 60)
  $two.TextFrame.TextRange.Text = "Alpha`rBeta"
  $empty = $slide.Shapes.AddTextbox(1, 50, 250, 600, 60)
  $main = Join-Path $root ($a.token + '.pptx')
  $p.SaveAs($main)
  $ro = Join-Path $root ($a.token + '-ro.pptx')
  $p.SaveCopyAs($ro)
  $null = $app.Presentations.Open($ro, -1, 0, 0)
  [ordered]@{ slideId = $slide.SlideID; shapeId = $box.Id; twoParagraphShapeId = $two.Id; emptyShapeId = $empty.Id; presentationsBefore = $before } | ConvertTo-Json
} elseif ($a.action -eq 'teardown') {
  Close-Selftest
  [ordered]@{ presentationsAfter = $app.Presentations.Count; rootExists = (Test-Path $root) } | ConvertTo-Json
}
