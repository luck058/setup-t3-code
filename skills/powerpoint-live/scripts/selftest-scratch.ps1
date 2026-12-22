# Body for selftest and scratch: builds, inspects and removes throwaway decks. Run by ps-run with $ARGS_B64 set.
# Actions: setup (selftest's decks), blank (scratch's one-slide deck), inspect and duplicate (selftest checks
# of what read does not show), teardown.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$a = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($ARGS_B64)) | ConvertFrom-Json
try { $app = [Runtime.InteropServices.Marshal]::GetActiveObject('PowerPoint.Application') }
catch {   # plain text, not CLIXML; selftest skips teardown on exit 2, since nothing was built
  [Console]::Error.WriteLine("pptlive: cannot attach to a running PowerPoint (not running, or running with a different elevation): $($_.Exception.Message)"); exit 2
}
# One folder per run, named by the run's random token, so cleanup touches only this run's files.
$root = Join-Path $env:TEMP $a.token
# FullNames of this run's decks as PowerPoint reported them; cleanup closes only these ($env:TEMP may
# be an 8.3 path that PowerPoint expands, so the folder path cannot be matched).
$owned = Join-Path $root 'owned.txt'

# This run's decks as recorded, keeping only the token's own file names, so an edited owned.txt cannot
# point teardown at another deck.
function Get-Owned {
  $names = if (Test-Path $owned) { @(Get-Content -Encoding UTF8 $owned) } else { @() }
  @($names | Where-Object { (Split-Path -Leaf $_) -in "$($a.token).pptx", "$($a.token)-ro.pptx" })
}
# Closes this run's decks and deletes its folder; returns how many of its decks are still open. Without
# owned.txt the folder is deleted only if empty (setup failed before saving).
function Close-Selftest {
  $names = Get-Owned
  foreach ($p in @($app.Presentations)) { if ($names -contains $p.FullName) { $p.Saved = -1; $p.Close() } }
  $left = @($app.Presentations | Where-Object { $names -contains $_.FullName }).Count
  if ((Test-Path $root) -and ((Test-Path $owned) -or -not (Get-ChildItem -Force $root))) { Remove-Item -Recurse -Force $root }
  $left
}
# The run's main deck, open in PowerPoint.
function Get-Main {
  $main = @(Get-Owned | Where-Object { (Split-Path -Leaf $_) -eq "$($a.token).pptx" })
  $p = @($app.Presentations | Where-Object { $main -contains $_.FullName })
  if ($p.Count -ne 1) { [Console]::Error.WriteLine("no open deck for $($a.token)"); exit 3 }
  $p[0]
}

if ($a.action -eq 'setup') {
  New-Item -ItemType Directory $root | Out-Null
  $p = $app.Presentations.Add(0)
  # Not the default size, so scratch's copy of a deck's slide size shows.
  $p.PageSetup.SlideWidth = 800; $p.PageSetup.SlideHeight = 500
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
} elseif ($a.action -eq 'blank') {
  # scratch start: one blank slide, with the slide size of the one deck the filter matches, if given.
  if ($a.deck) {
    $like = @($app.Presentations | Where-Object { $_.FullName.IndexOf($a.deck, [StringComparison]::OrdinalIgnoreCase) -ge 0 })
    if ($like.Count -ne 1) { [Console]::Error.WriteLine("scratch: '$($a.deck)' matches $($like.Count) open decks, not one"); exit 3 }
    $size = @($like[0].PageSetup.SlideWidth, $like[0].PageSetup.SlideHeight)
  }
  New-Item -ItemType Directory $root | Out-Null
  $p = $null
  # A failure closes the deck and removes the folder: the caller never gets a token to stop it with.
  try {
    $p = $app.Presentations.Add(0)
    $p.SaveAs((Join-Path $root ($a.token + '.pptx')))
    Add-Content -Encoding UTF8 $owned $p.FullName
    if ($size) { $p.PageSetup.SlideWidth = $size[0]; $p.PageSetup.SlideHeight = $size[1] }
    $slide = $p.Slides.Add(1, 12)   # ppLayoutBlank
    $p.Save()
    $result = [ordered]@{ deck = $a.token + '.pptx'; slideId = $slide.SlideID; token = $a.token
                          width = $p.PageSetup.SlideWidth; height = $p.PageSetup.SlideHeight }
  } catch {
    $err = $_.Exception.Message
    if ($p) { try { $p.Saved = -1; $p.Close() } catch { } }
    Remove-Item -Recurse -Force $root -ErrorAction SilentlyContinue
    [Console]::Error.WriteLine("scratch: could not build the deck: $err"); exit 1
  }
  $result | ConvertTo-Json -Compress
} elseif ($a.action -eq 'inspect') {
  # What read does not report, for selftest's draw checks; $null where a shape has no such property.
  function Get-Or($block) { try { & $block } catch { $null } }
  $p = Get-Main
  $shapes = foreach ($sh in $p.Slides.FindBySlideID([int]$a.slideId).Shapes) {
    $o = [ordered]@{ id = $sh.Id; name = $sh.Name; autoShapeType = (Get-Or { $sh.AutoShapeType }); lineWeight = (Get-Or { $sh.Line.Weight })
                     beginArrow = (Get-Or { $sh.Line.BeginArrowheadStyle }); endArrow = (Get-Or { $sh.Line.EndArrowheadStyle })
                     tag = (Get-Or { $sh.Tags.Item('PPTLIVE_DRAW') }) }
    if ($sh.HasTextFrame -and $sh.TextFrame.HasText) {
      $o['spacing'] = $sh.TextFrame2.TextRange.Font.Spacing; $o['paragraphs'] = $sh.TextFrame.TextRange.Paragraphs().Count
    }
    $o
  }
  [ordered]@{ shapes = @($shapes) } | ConvertTo-Json -Depth 4 -Compress
} elseif ($a.action -eq 'duplicate') {
  # A copy on the same slide, as a co-author's copy and paste makes; it carries the original's tags.
  $p = Get-Main
  $orig = @($p.Slides.FindBySlideID([int]$a.slideId).Shapes | Where-Object { $_.Id -eq [int]$a.shapeId })[0]
  # One expression: Duplicate returns a ShapeRange, which a pipeline would unroll.
  [ordered]@{ id = $orig.Duplicate().Item(1).Id } | ConvertTo-Json -Compress
} elseif ($a.action -eq 'teardown') {
  $left = Close-Selftest
  [ordered]@{ ownedOpen = $left; rootExists = (Test-Path $root) } | ConvertTo-Json
}
