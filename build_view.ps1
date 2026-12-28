$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$base='D:\steam\steamapps\common\Hero Realms\hr_Data\Managed'
$original='../diagnostics/live-1227/original.dll'
if((Get-FileHash $original).Hash -ne 'E29253B4DEE6C9D395693C64C4D4AF40BAC1AB751F05434D5FA96CBA6121955D'){throw 'Source changed'}
$ref=@('mscorlib','System','System.Core')|ForEach-Object {"/r:$base\$_.dll"}
& 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe' /noconfig /nologo /nostdlib /codepage:65001 /target:library /out:HeroRealmsZhView.dll $ref ui/words.cs ui/view.cs
if($LASTEXITCODE){throw 'compile'}
[void][Reflection.Assembly]::LoadFrom((Resolve-Path ..\..\mod\Mono.Cecil.dll))
$res=[Mono.Cecil.DefaultAssemblyResolver]::new()
$res.AddSearchDirectory($base)
$rd=[Mono.Cecil.ReaderParameters]::new();$rd.AssemblyResolver=$res
$asm=[Mono.Cecil.AssemblyDefinition]::ReadAssembly((Resolve-Path $original).Path,$rd)
$mod=$asm.MainModule
$api=[Mono.Cecil.AssemblyDefinition]::ReadAssembly((Resolve-Path HeroRealmsZhView.dll).Path,$rd).MainModule.GetType('HeroRealmsZhView')
$oc=[Mono.Cecil.Cil.OpCodes]
$labels=Get-Content labels.json -Raw |ConvertFrom-Json -AsHashtable
$report=[System.Collections.Generic.List[string]]::new()
function Edit-DisplaySite($type,$method,$offset,$target,$transform){
 $m=$mod.GetType($type).Methods.Where({$_.Name -eq $method -and $_.HasBody -and $_.Body.Instructions.Where({$_.Offset -eq $offset -and $_.Operand.Name -eq $target}).Count -eq 1})
 if($m.Count -ne 1){throw "unrecognized method $type $method $offset"}
 $pr=$m[0].Body.GetILProcessor()
 $at=$m[0].Body.Instructions.Where({$_.Offset -eq $offset})[0]
 $call=$pr.Create($oc::Call,$mod.ImportReference($api.Methods.Where({$_.Name -eq $transform})[0]))
 if($target -eq 'set_text'){
  if($at.Operand.FullName -ne 'System.Void TMPro.TMP_Text::set_text(System.String)'){throw 'unknown setter'}
  $copy=$pr.Create($at.OpCode,$at.Operand)
  $at.OpCode=$call.OpCode;$at.Operand=$call.Operand
  $pr.InsertAfter($at,$copy)
 }else{
  if($at.Operand.ReturnType.FullName -ne 'System.String'){throw 'expected string'}
  $pr.InsertAfter($at,$call)
 }
 $report.Add("$type $method $offset $target $transform")
}
Edit-DisplaySite CardGalleryController SetLabel 0x21 set_text Label
Edit-DisplaySite AcquireView SetCardTypeText 0x7 set_text Label
Edit-DisplaySite 'herorealms.herocreation.HeroCreationCardsPopup/<>c__DisplayClass10_1' '<Setup>b__1' 0x2f set_text Label
Edit-DisplaySite HeroAvatarView SetStyle 0x39 Concat Label
Edit-DisplaySite SettingsRow Setup 0x21 set_text Label
Edit-DisplaySite SettingsRow SelectIndex 0x5a set_text Label
Edit-DisplaySite UiStyleText Apply 0xcb set_text Label
Edit-DisplaySite CardZoomView SetupZoomedCard 0x11b set_text Label
Edit-DisplaySite UiViewCard SetUpBuffs 0x7f set_text Label
Edit-DisplaySite Assets.Battleboard.Scripts.view.MenuView Setup 0x8d set_text Menu
Edit-DisplaySite BattleboardGameLog OnEnable 0x7f Replace Record
Edit-DisplaySite newsfeed.NewsItem SetView 0x33 set_text News
Edit-DisplaySite newsfeed.NewsItem SetView 0x44 set_text News
$ns='HeroRealms.Battleboard.Scripts.controller.'
$sites=@{
 'NewGameVSAIView'='SetupNewGameView|SetupContinueView|SetupNewGame|ChangeNextStepStyle'
 'NewGameVSAIView/<>c__DisplayClass52_0'='<StartCampaignChapters>b__0'
 'Assets.Battleboard.Scripts.view.MenuView'='Show'
 'HeroAvatarView'='SetStyle'
 ($ns+'BbEventHandler')='ExecEventInternal'
 ($ns+'StandardInputController')='SetupNextButton|ShowReplayInput|CreateStandardInputScreen|ShowReserve|ShowGameOver|OppInput|ViewBattleboardInput'
 ($ns+'TargetCardsEffectController')='TutorialTargetedCardsEffectInput|TargetedCardsEffectInput'
 ($ns+'ControllerActions')='EndTurn|AttackCards'
}
foreach($t in $sites.Keys){
 foreach($m in $mod.GetType($t).Methods){
  if(!$m.HasBody -or $m.Name -notmatch ('^('+$sites[$t]+')$')){continue}
  foreach($i in $m.Body.Instructions){
   if($i.OpCode.Code -eq 'Ldstr' -and $labels.ContainsKey($i.Operand)){
    $report.Add("$t $($m.Name) $($i.Offset) [$($i.Operand)] -> $($labels[$i.Operand])")
    $i.Operand=[string]$labels[$i.Operand]
   }
  }
 }
}
foreach($t in $mod.Types){
 foreach($m in $t.Methods){
  if(!$m.HasBody -or !$m.Body.Instructions.Where({$_.OpCode.Code -eq 'Call' -and $_.Operand.DeclaringType.Name -eq 'HeroRealmsZhView'}).Count){continue}
  foreach($i in $m.Body.Instructions){
   if($i.OpCode.OperandType.ToString() -eq 'ShortInlineBrTarget'){
    $wide=$i.OpCode.Code.ToString().Replace('_S','')
    $i.OpCode=$oc::$wide
   }
  }
 }
}
$asm.Write((Join-Path $PSScriptRoot 'UI-local.dll'))
$report | Sort-Object |Set-Content sites.txt
Get-Content sites.txt


