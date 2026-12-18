# pptlive list: the matched deck's name, read-only and saved state, and slide count. Runs after pptlive.ps1 (see there).
try {
  [ordered]@{ fullName = $deck.FullName; readOnly = [bool]$deck.ReadOnly; saved = [bool]$deck.Saved
              slides = $deck.Slides.Count } | ConvertTo-Json -Compress
} catch { Fail 1 "unexpected error: $($_.Exception.Message)" }
