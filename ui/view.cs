using System;
using System.Text.RegularExpressions;
using System.Collections.Generic;
public static partial class HeroRealmsZhView {
 public static string Label(string s) {
  if (string.IsNullOrEmpty(s))return s;
  string result;
  return words.TryGetValue(s.Trim(),out result) ? result : s;
 }
 public static string Menu(string s){
  if(string.IsNullOrEmpty(s))return s;
  Match m=Regex.Match(s,@"^AI Game\s+(easy|medium|hard|expert|normal)$",RegexOptions.IgnoreCase);
  if(m.Success)return "人机对战\n"+Label(m.Groups[1].Value);
  return Label(s);
 }
 public static string News(string s){
  if(string.IsNullOrEmpty(s))return s;
  string flat=Regex.Replace(s,@"\s+"," ").Trim();
  string value;
  if(words.TryGetValue(flat,out value))return value;
  if(Regex.IsMatch(flat,@"^Adds 32 new cards and level cap increase!\s*Click here for details!$",RegexOptions.IgnoreCase))return "新增32张卡牌并提升等级上限！点击查看详情。";
  if(Regex.IsMatch(flat,"^Tournaments are now available! Tap .Play Online. then .Tourney. to join a tournament[.]?$",RegexOptions.IgnoreCase))return "锦标赛现已开放！选择“在线对战”再进入“锦标赛”即可参加。";
  return s;
 }
 public static string Record(string s){
  if(string.IsNullOrEmpty(s))return s;
  if(s=="Play All"||s=="End Turn")return Label(s);
  string t=Regex.Replace(s,@" TURN (\d+) "," 第$1回合 ");
  t=t.Replace("Start of Game","开局").Replace("Start of Turn","回合开始").Replace("End of Turn","回合结束").Replace("On Play","打出时").Replace("On Expend","横置时").Replace("On Acquire","获取时").Replace("On Sacrifice","献祭时");
  t=t.Replace("Start hand draw counters","起手抽牌计数器").Replace("Draw start hand","抽起手牌").Replace("Normal discard","常规弃牌").Replace("TurnCounter","回合计数器").Replace(">Reserve<",">备用区<");
  t=t.Replace("</i> of ","</i> · ").Replace(" activated"," 已触发").Replace(" sacrificed by "," 被献祭，来自 ").Replace(" from "," 来自 ");
  t=Regex.Replace(t,@" draws (\d+) card\(s\) to Hand"," 抽$1张牌加入手牌");
  t=Regex.Replace(t,@"\(Hand: (\d+) card\(s\)\)","（手牌 $1张）");
  t=Regex.Replace(t,@" takes (\d+) damage"," 受到$1点伤害").Replace(" gets "," 获得 ").Replace(" Gold "," 金币 ").Replace(" Combat "," 战力 ").Replace(" Health "," 生命 ").Replace("(Gold: ","(金币 ").Replace("(Combat: ","(战力 ");
  return Regex.Replace(t,@"\s*\(Health: (-?\d+)\)","（生命 $1）");
 }
}

