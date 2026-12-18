# pptlive read: slide titles, or one slide's shapes, text runs and comments. Runs after pptlive.ps1 (see there).
# Take the slide and a comment index, never the comment itself, like Get-RunFormat. A reply's own
# Replies returns its siblings, so replies are read one level deep only.
function Get-CommentInfo($slide, $i) {
  $c = $slide.Comments.Item($i)
  $o = [ordered]@{ author = $c.Author; initials = $c.AuthorInitials; text = $c.Text
                   dateTime = $c.DateTime.ToString('yyyy-MM-ddTHH:mm:ss'); left = $c.Left; top = $c.Top }
  try {
    $replies = New-Object System.Collections.ArrayList
    $n = $c.Replies.Count
    for ($j = 1; $j -le $n; $j++) { $r = $c.Replies.Item($j); [void]$replies.Add([ordered]@{ author = $r.Author; text = $r.Text }) }
    $o['replies'] = $replies.ToArray()
  } catch { $o['replies'] = $null }   # unreadable, unlike [] (no replies)
  $o
}
try {
  if (-not $a.slideId) {
    $titles = New-Object System.Collections.ArrayList
    foreach ($s in $deck.Slides) {
      $t = $null
      if ($s.Shapes.HasTitle) { $t = $s.Shapes.Title.TextFrame.TextRange.Text }
      [void]$titles.Add([ordered]@{ index = $s.SlideIndex; slideId = $s.SlideID; layout = $s.CustomLayout.Name; title = $t })
    }
    ConvertTo-Json -Compress -InputObject $titles.ToArray()
  } else {
    $slide = Get-Slide $a.slideId
    $comments = New-Object System.Collections.ArrayList
    for ($i = 1; $i -le $slide.Comments.Count; $i++) { [void]$comments.Add((Get-CommentInfo $slide $i)) }
    $shapes = New-Object System.Collections.ArrayList
    foreach ($sh in $slide.Shapes) {
      $o = [ordered]@{ id = $sh.Id; name = $sh.Name; type = $sh.Type; left = $sh.Left; top = $sh.Top; width = $sh.Width; height = $sh.Height }
      if ($sh.HasTextFrame -and $sh.TextFrame.HasText) { $o['text'] = $sh.TextFrame.TextRange.Text; $o['runs'] = Get-Runs $sh }
      [void]$shapes.Add($o)
    }
    [ordered]@{ index = $slide.SlideIndex; slideId = $slide.SlideID; layout = $slide.CustomLayout.Name
                animations = $slide.TimeLine.MainSequence.Count
                comments = $comments.ToArray(); shapes = $shapes } | ConvertTo-Json -Depth 8 -Compress
  }
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
