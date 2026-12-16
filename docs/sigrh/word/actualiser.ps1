<#
.SYNOPSIS
  Régénère les Word du dossier de cadrage SIGRH et les PDF des guides depuis les Markdown.
.DESCRIPTION
  Construit dans un dossier temporaire, recalcule sommaires et pieds de page avec Word,
  puis remplace les fichiers de ce dossier. Fermez d'abord ces documents dans Word.
#>
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$open = Get-ChildItem -LiteralPath $here -Filter '~$*' -Force -ErrorAction SilentlyContinue
if ($open) { throw "Un document est ouvert dans Word : $($open.Name -join ', ')" }
$work = Join-Path ([IO.Path]::GetTempPath()) ("sigrh-word-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $work | Out-Null
try {
    & uv run --no-project --with python-docx python -I (Join-Path $here 'generer_word.py') $work
    if ($LASTEXITCODE -ne 0) { throw 'La génération a échoué : rien n''est remplacé.' }
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    try {
        foreach ($file in Get-ChildItem -LiteralPath $work -Filter *.docx) {
            $doc = $word.Documents.Open($file.FullName, $false, $false, $false)
            foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
            $doc.Fields.Update() | Out-Null
            foreach ($section in $doc.Sections) { foreach ($kind in 1, 2) { $section.Footers.Item($kind).Range.Fields.Update() | Out-Null } }
            $doc.Save()
            if ($file.Name -like '*CAD-08*' -or $file.Name -like '*CAD-09*' -or $file.Name -like '*CAD-12*') { $doc.ExportAsFixedFormat(($file.FullName -replace '\.docx$', '.pdf'), 17) }
            "$($file.Name) : $($doc.ComputeStatistics(2)) pages"
            $doc.Close(0)
        }
    } finally { $word.Quit() }
    Copy-Item -Path (Join-Path $work '*') -Destination $here -Include *.docx, *.pdf -Force
} finally {
    Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
}
