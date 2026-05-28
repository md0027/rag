$allStories = @(
  @{id="us_031"; epic="EP-007"},
  @{id="us_032"; epic="EP-007"},
  @{id="us_033"; epic="EP-007"},
  @{id="us_034"; epic="EP-008"},
  @{id="us_035"; epic="EP-008"},
  @{id="us_036"; epic="EP-008"},
  @{id="us_037"; epic="EP-009"},
  @{id="us_038"; epic="EP-009"},
  @{id="us_039"; epic="EP-009"}
)
$base = "c:\Users\ShaukathAhmed\Desktop\project\rag\.propel\context\tasks"
foreach ($s in $allStories) {
    $path = "$base\$($s.epic)\$($s.id)\$($s.id).md"
    $c = [System.IO.File]::ReadAllText($path)
    $hasFrontmatter = $c -match "(?s)^---.*?---"
    $hasH1 = $c -match "(?m)^# US_"
    $hasH2Desc = $c -match "## Description"
    $hasH2AC = $c -match "## Acceptance Criteria"
    $hasH2Edge = $c -match "## Edge Cases"
    $hasH2Trace = $c -match "## Traceability"
    $hasH2Visual = $c -match "## Visual Design Context"
    $t1 = ([int]$hasFrontmatter+[int]$hasH1+[int]$hasH2Desc+[int]$hasH2AC+[int]$hasH2Edge+[int]$hasH2Trace+[int]$hasH2Visual)*100/7
    $hasStoryTitle = $c -match "## Story Title"
    $hasAsA = $c -match "As a "
    $hasIWant = $c -match "I want "
    $hasSoThat = $c -match "so that "
    $hasGiven = ([regex]::Matches($c,"(?m)^\*\*Given\*\*")).Count -ge 1
    $hasWhen = ([regex]::Matches($c,"(?m)^\*\*When\*\*")).Count -ge 1
    $hasThen = ([regex]::Matches($c,"(?m)^\*\*Then\*\*")).Count -ge 1
    $hasDeps = $c -match "Dependencies"
    $t2 = ([int]$hasStoryTitle+[int]$hasAsA+[int]$hasIWant+[int]$hasSoThat+[int]$hasGiven+[int]$hasWhen+[int]$hasThen+[int]$hasDeps)*100/8
    $hasSP = $c -match "story_points"
    $hasAC3 = ([regex]::Matches($c,"(?m)^### AC-")).Count -ge 3
    $hasEdge3 = ([regex]::Matches($c,"(?m)^\- \*\*")).Count -ge 3
    $hasReq = $c -match "(FR|TR|NFR|AIR|DR)-\d+"
    $hasWire = $c -match "(Wireframe|PENDING|N/A)"
    $t3 = ([int]$hasSP+[int]$hasAC3+[int]$hasEdge3+[int]$hasReq+[int]$hasWire)*100/5
    $hasEpic = $c -match "$($s.epic)"
    $hasDep = $c -match "US_0(01|02|03|04|05|06|07|08|09|10|11|12|13|14|15|16|27|30)"
    $t4 = ([int]$hasEpic+[int]$hasDep)*100/2
    $hasUI = $c -match "Visual Design"
    $hasAcc = $c -match "(aria|WCAG|keyboard|screen reader|accessible|accessibility)"
    $hasOWASP = $c -match "(XSS|OWASP|injection|CORS|sanitiz|escape|validate|safe|traversal|A0[0-9]|redact)"
    $t5 = ([int]$hasUI+[int]$hasAcc+[int]$hasOWASP)*100/3
    $w = [math]::Round($t1*0.10 + $t2*0.20 + $t3*0.25 + $t4*0.25 + $t5*0.20, 1)
    Write-Output "$($s.id)|$($s.epic)|T1=$([math]::Round($t1,0))|T2=$([math]::Round($t2,0))|T3=$([math]::Round($t3,0))|T4=$([math]::Round($t4,0))|T5=$([math]::Round($t5,0))|W=$w"
}
