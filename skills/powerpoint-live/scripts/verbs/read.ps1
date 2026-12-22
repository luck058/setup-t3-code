# pptlive read: slide titles, one slide's shapes, text runs and comments, or every slide's (--all). Runs after pptlive.ps1 (see there).
# Take the slide and a comment index, never the comment itself, like Get-RunFormat. A reply's own
# Replies returns its siblings, so replies are read one level deep only.
function Get-CommentInfo($slide, $i) {
  $c = $slide.Comments.Item($i)
  $o = [ordered]@{ author = $c.Author; initials = $c.AuthorInitials; text = $c.Text
                   dateTime = $c.DateTime.ToString('yyyy-MM-ddTHH:mm:ss'); left = $c.Left; top = $c.Top }
  # Retried while PowerPoint is busy, so a busy moment does not show as unreadable. Set inside the block:
  # returning the array from Invoke-Com would unroll a single reply.
  try {
    Invoke-Com {
      $replies = New-Object System.Collections.ArrayList
      $n = $c.Replies.Count
      for ($j = 1; $j -le $n; $j++) { $r = $c.Replies.Item($j); [void]$replies.Add([ordered]@{ author = $r.Author; text = $r.Text }) }
      $o['replies'] = $replies.ToArray()
    }
  } catch { $o['replies'] = $null }   # unreadable, unlike [] (no replies)
  $o
}
# The title placeholder's text, else the first non-blank line of the first top-level shape with text
# (back-to-front order), else $null.
function Get-Title($slide) {
  if ($slide.Shapes.HasTitle) {
    $t = $slide.Shapes.Title.TextFrame.TextRange.Text
    if ($t -and $t.Trim()) { return $t }
  }
  foreach ($sh in $slide.Shapes) {
    if ($sh.HasTextFrame -and $sh.TextFrame.HasText) {
      $line = @($sh.TextFrame.TextRange.Text -split $lineBreak | Where-Object { $_.Trim() })[0]
      if ($line) { return $line }
    }
  }
  $null
}
# A visible, not fully transparent solid fill or line as RRGGBB, else $null (also when unreadable once
# Invoke-Com's busy retries are spent, so a busy moment does not read as no fill).
function Get-FillHex($sh) {
  try { Invoke-Com { $f = $sh.Fill; if ($f.Visible -and $f.Type -eq 1 -and $null -ne $f.Transparency -and $f.Transparency -lt 1) { Get-Hex $f.ForeColor.RGB } else { $null } } } catch { $null }
}
function Get-LineHex($sh) {
  try { Invoke-Com { $l = $sh.Line; if ($l.Visible -and $null -ne $l.Transparency -and $l.Transparency -lt 1) { Get-Hex $l.ForeColor.RGB } else { $null } } } catch { $null }
}
function Get-SlideDetail($slide) {
  $comments = New-Object System.Collections.ArrayList
  for ($i = 1; $i -le $slide.Comments.Count; $i++) { [void]$comments.Add((Get-CommentInfo $slide $i)) }
  $shapes = New-Object System.Collections.ArrayList
  foreach ($sh in $slide.Shapes) {
    $o = [ordered]@{ id = $sh.Id; name = $sh.Name; type = $sh.Type; left = $sh.Left; top = $sh.Top; width = $sh.Width; height = $sh.Height
                     fill = (Get-FillHex $sh); line = (Get-LineHex $sh) }
    if ($sh.HasTextFrame) {
      $tf = $sh.TextFrame
      $o['margins'] = [ordered]@{ left = $tf.MarginLeft; top = $tf.MarginTop; right = $tf.MarginRight; bottom = $tf.MarginBottom }
      if ($tf.HasText) { $o['text'] = $tf.TextRange.Text; $o['runs'] = Get-Runs $sh }
    }
    [void]$shapes.Add($o)
  }
  [ordered]@{ index = $slide.SlideIndex; slideId = $slide.SlideID; layout = $slide.CustomLayout.Name; title = (Get-Title $slide)
              animations = $slide.TimeLine.MainSequence.Count; comments = $comments.ToArray(); shapes = $shapes.ToArray() }
}
try {
  if ($a.all) {
    $all = New-Object System.Collections.ArrayList
    $slides = $deck.Slides
    if ($null -eq $slides) { Fail 1 'could not read the slides' }   # not an empty deck
    foreach ($s in $slides) { [void]$all.Add((Get-SlideDetail $s)) }
    ConvertTo-Json -Depth 9 -Compress -InputObject $all.ToArray()
  } elseif (-not $a.slideId) {
    $titles = New-Object System.Collections.ArrayList
    foreach ($s in $deck.Slides) {
      [void]$titles.Add([ordered]@{ index = $s.SlideIndex; slideId = $s.SlideID; layout = $s.CustomLayout.Name; title = (Get-Title $s) })
    }
    ConvertTo-Json -Compress -InputObject $titles.ToArray()
  } else {
    Get-SlideDetail (Get-Slide $a.slideId) | ConvertTo-Json -Depth 8 -Compress
  }
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
