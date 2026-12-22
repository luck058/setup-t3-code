# pptlive comment: one comment on a slide, placed at a shape if one is given. Runs after pptlive.ps1 (see there).
try {
  if ($deck.ReadOnly) { Fail 4 'presentation is read-only' }
  if (-not $a.text) { Fail 4 'comment text is required' }
  if ($a.text -match $lineBreak) { Fail 4 'comment text must be one line' }
  $slide = Get-Slide $a.slideId
  # COM cannot attach a comment to a shape, so a shape's comment goes at its top right corner.
  $left = 10; $top = 10
  if ($a.shapeId) { $shape = Get-Shape $slide $a.shapeId; $left = $shape.Left + $shape.Width; $top = $shape.Top }
  # Legacy comments take this name; modern comments use the signed-in account whatever is passed.
  $info = Get-ItemProperty 'HKCU:\Software\Microsoft\Office\Common\UserInfo' -ErrorAction SilentlyContinue
  $author = if ($info.UserName) { $info.UserName } else { $env:USERNAME }
  $initials = if ($info.UserInitials) { $info.UserInitials } else { $author.Substring(0, 1) }
  $countBefore = $slide.Comments.Count
  # Add is hidden but works; Add2 binds the comment to whichever account a passed UserID names,
  # and the only source of one is an existing comment, possibly a co-author's.
  $null = Invoke-Com { $script:added = $slide.Comments.Add($left, $top, $author, $initials, $a.text) }
  # The comment exists from here on: a failed read-back must not read as "retry", which would post it twice.
  try {
    $got = Invoke-Com { [ordered]@{ author = $script:added.Author; initials = $script:added.AuthorInitials; text = $script:added.Text
                                    left = $script:added.Left; top = $script:added.Top } }
    $countAfter = Invoke-Com { $slide.Comments.Count }
  } catch { Fail 5 "the comment was added but could not be read back ($($_.Exception.Message)); do not retry. Read the slide to check it." }
  if ($got.text -cne $a.text -or $countAfter -ne $countBefore + 1) {
    Fail 5 "comment read back as '$($got.text)' with $countAfter comments on the slide (was $countBefore); expected '$($a.text)' and one more. Check the Comments pane and delete a wrong comment by hand."
  }
  [ordered]@{ comment = $got; commentsBefore = $countBefore; commentsAfter = $countAfter } | ConvertTo-Json -Compress
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
