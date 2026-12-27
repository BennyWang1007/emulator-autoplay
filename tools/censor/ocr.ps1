# Reads every image with the OCR of Windows, in three languages. Usage: ocr.ps1 <folder> <output.txt>
param([string]$Folder, [string]$Output)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Storage.StorageFile, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(); $t.Result }
$engines = 'zh-Hant-TW', 'ja', 'en-US' | ForEach-Object { [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new($_)) }
$lines = foreach ($f in Get-ChildItem $Folder -File) {
  $file = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($f.FullName)) ([Windows.Storage.StorageFile])
  $s = Wait-Op ($file.OpenAsync('Read')) ([Windows.Storage.Streams.IRandomAccessStream])
  $d = Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $b = Wait-Op ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
  foreach ($e in $engines) { $r = Wait-Op ($e.RecognizeAsync($b)) ([Windows.Media.Ocr.OcrResult]); foreach ($l in $r.Lines) { "$($f.Name)`t$($e.RecognizerLanguage.LanguageTag)`t$($l.Text)" } }
  $s.Dispose()
}
$lines | Out-File $Output -Encoding utf8
