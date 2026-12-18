# Body for selftest: builds and removes the throwaway decks. Run by ps-run with $ARGS_B64 set.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$a = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($ARGS_B64)) | ConvertFrom-Json
$app = [Runtime.InteropServices.Marshal]::GetActiveObject('PowerPoint.Application')
# One folder per run, named by the run's random token, so cleanup touches only this run's files.
$root = Join-Path $env:TEMP $a.token
# FullNames of this run's decks as PowerPoint reported them; cleanup closes only these ($env:TEMP may
# be an 8.3 path that PowerPoint expands, so the folder path cannot be matched).
$owned = Join-Path $root 'owned.txt'

# Closes this run's decks and deletes its folder; returns how many of its decks are still open.
function Close-Selftest {
  $names = if (Test-Path $owned) { @(Get-Content -Encoding UTF8 $owned) } else { @() }
  foreach ($p in @($app.Presentations)) { if ($names -contains $p.FullName) { $p.Saved = -1; $p.Close() } }
  $left = @($app.Presentations | Where-Object { $names -contains $_.FullName }).Count
  if (Test-Path $root) { Remove-Item -Recurse -Force $root }
  $left
}

if ($a.action -eq 'setup') {
  New-Item -ItemType Directory $root | Out-Null
  $p = $app.Presentations.Add(0)
  # Saved and recorded before it is built, so teardown closes it even if building fails or times out.
  $main = Join-Path $root ($a.token + '.pptx')
  $p.SaveAs($main)
  Add-Content -Encoding UTF8 $owned $p.FullName
  $slide = $p.Slides.AddSlide(1, $p.SlideMaster.CustomLayouts(7))
  $box = $slide.Shapes.AddTextbox(1, 50, 50, 600, 60)
  $emoji = [char]::ConvertFromUtf32(0x1F600)
  $tr = $box.TextFrame.TextRange
  $tr.Text = "Alpha Beta Gamma Delta $emoji Tail"
  $tr.Characters(7, 4).Font.Bold = -1
  $tr.Characters(7, 4).Font.Color.RGB = 255
  $tr.Characters(12, 5).Font.Italic = -1
  $tr.Characters(12, 5).ActionSettings(1).Hyperlink.Address = 'https://example.com/'
  $hover = $tr.Characters(18, 5).ActionSettings(2)   # mouse-over on "Delta"
  $hover.Action = 7                                  # ppActionHyperlink
  $hover.Hyperlink.Address = 'https://example.org/'
  # Distinct channels, so read's RRGGBB shows the byte order: COM's integer has red in the low byte.
  $box.Fill.Visible = -1; $box.Fill.Solid(); $box.Fill.ForeColor.RGB = 0x563412   # reads 123456
  $box.Line.Visible = -1; $box.Line.ForeColor.RGB = 0x00FF00                      # reads 00FF00
  $box.TextFrame.MarginLeft = 11
  $two = $slide.Shapes.AddTextbox(1, 50, 150, 600, 60)
  $two.TextFrame.TextRange.Text = "Alpha`rBeta"
  $two.TextFrame.TextRange.Characters(7, 4).ActionSettings(2).Action = 1   # mouse-over Next Slide on "Beta"
  $empty = $slide.Shapes.AddTextbox(1, 50, 250, 600, 60)
  # A fill and line that cannot be seen, which read reports as null.
  $empty.Fill.Visible = -1; $empty.Fill.Solid(); $empty.Fill.Transparency = 1
  $empty.Line.Visible = -1; $empty.Line.Transparency = 1
  $edge = $slide.Shapes.AddTextbox(1, 50, 350, 600, 60)
  $edge.TextFrame.TextRange.Text = 'banana xy'
  $edge.TextFrame.TextRange.Characters(8, 1).Font.BaselineOffset = 0.3
  $edge.TextFrame.TextRange.Characters(9, 1).Font.BaselineOffset = 0.2
  # Title and Content, unlike the Blank slides around it, so add's layout choice shows.
  $slide2 = $p.Slides.AddSlide(2, $p.SlideMaster.CustomLayouts(2))
  # Its title placeholder stays empty, so read's title falls back to this box's first non-blank line.
  $slide2.Shapes.AddTextbox(1, 50, 300, 600, 60).TextFrame.TextRange.Text = "`rSecond`rmore"
  $slide3 = $p.Slides.AddSlide(3, $p.SlideMaster.CustomLayouts(7))
  $line = $slide3.Shapes.AddLine(50, 50, 300, 50)   # a shape with no text frame
  # A comment with a reply already on the slide, as on a reviewed deck. A failure is reported, not
  # thrown, so the other cases still run.
  $seedError = $null
  try {
    $c = $slide.Comments.Add(10, 10, 'Selftest', 'ST', 'seeded')
    $null = $c.Replies.Add(10, 10, 'Selftest', 'ST', 'seeded reply')
  } catch { $seedError = $_.Exception.Message }
  $p.Save()
  $ro = Join-Path $root ($a.token + '-ro.pptx')
  $p.SaveCopyAs($ro)
  $rop = $app.Presentations.Open($ro, -1, 0, 0)
  Add-Content -Encoding UTF8 $owned $rop.FullName
  [ordered]@{ slideId = $slide.SlideID; shapeId = $box.Id; twoParagraphShapeId = $two.Id; emptyShapeId = $empty.Id
              edgeShapeId = $edge.Id; slide2Id = $slide2.SlideID; slide3Id = $slide3.SlideID
              titleShapeId = $slide2.Shapes.Title.Id; lineShapeId = $line.Id; seedError = $seedError } | ConvertTo-Json
} elseif ($a.action -eq 'teardown') {
  $left = Close-Selftest
  [ordered]@{ ownedOpen = $left; rootExists = (Test-Path $root) } | ConvertTo-Json
}
