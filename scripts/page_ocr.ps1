param([Parameter(Mandatory=$true)][string]$Directory)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$method = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetGenericArguments().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1
function Await-Result($operation, $type) {
    $task = $method.MakeGenericMethod($type).Invoke($null,@($operation))
    $task.Wait()
    $task.Result
}
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$rows = foreach ($page in Get-ChildItem -LiteralPath $Directory -Filter 'page-*.jpg' | Sort-Object Name) {
    $file = Await-Result ([Windows.Storage.StorageFile]::GetFileFromPathAsync($page.FullName)) ([Windows.Storage.StorageFile])
    $stream = Await-Result ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $decoder = Await-Result ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Await-Result ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $result = Await-Result ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    foreach ($line in $result.Lines) {
        $boxes = @($line.Words | ForEach-Object { $b=$_.BoundingRect; ,@($b.X,$b.Y,$b.Width,$b.Height) })
        [pscustomobject]@{page=[int]($page.BaseName.Split('-')[-1]);text=$line.Text;word_boxes=$boxes;confidence=$null}
    }
    $bitmap.Dispose()
    $stream.Dispose()
}
ConvertTo-Json -InputObject @($rows) -Depth 8 | Set-Content -LiteralPath (Join-Path $Directory 'ocr.json') -Encoding UTF8
