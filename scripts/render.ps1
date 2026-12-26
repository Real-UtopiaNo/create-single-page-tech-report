# Read-only visual check for a locally authored PowerPoint file on Windows.
param(
    [Parameter(Mandatory=$true)][string]$Deck,
    [Parameter(Mandatory=$true)][string]$Output
)
$ErrorActionPreference = 'Stop'
$file = Get-Item -LiteralPath $Deck
if ($file.Extension -ine '.pptx' -or $file.PSIsContainer) {throw 'Expected a .pptx file'}
$folder = New-Item -ItemType Directory -Path $Output -ErrorAction Stop
$app = $null
$doc = $null
try {
    $app = New-Object -ComObject PowerPoint.Application
    $doc = $app.Presentations.Open($file.FullName, -1, 0, 0)
    $height = [int][Math]::Round(1920 * $doc.PageSetup.SlideHeight / $doc.PageSetup.SlideWidth)
    foreach ($slide in $doc.Slides) {
        $name = 'P' + $slide.SlideIndex + '.png'
        $slide.Export((Join-Path $folder.FullName $name), 'PNG', 1920, $height)
        Write-Output "$name $($slide.Shapes.Count) shapes"
    }
    Write-Output "PowerPoint $($app.Version) rendered $($doc.Slides.Count) slide(s)"
} finally {
    if ($null -ne $doc) {
        $doc.Close()
        [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($doc)
    }
    if ($null -ne $app) {
        [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($app)
    }
}
