using System;
using System.Windows.Automation;
using System.Runtime.InteropServices;
using System.Text.RegularExpressions;

class Scene {
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    static bool Has(string s,string pattern) {
        return Regex.IsMatch(s,pattern,RegexOptions.IgnoreCase);
    }
    static string Classify(string s) {
        if(Has(s,"password|验证码|账户|密码|私钥|密钥|登录|sign in|信用卡|银行|支付")) return "";
        if(Has(s,"traceback|syntaxerror|exception|编译失败")) return "error";
        if(Has(s,@"import numpy|def \w+\(|javascript|python")) return "code";
        if(Has(s,"页岩|孔隙|核磁|实验结果|参考文献|abstract")) return "paper";
        if(Has(s,"音乐|歌单|music")) return "music";
        if(Has(s,"游戏|steam|像素")) return "game";
        return "";
    }
    [MTAThread]
    static int Main(string[] args) {
        if(args.Length==1 && args[0]=="test")
            return Classify("Python")=="code" && Classify("核磁共振")=="paper" && Classify("密码 Python")=="" ? 0:1;
        try {
            IntPtr hwnd=new IntPtr(long.Parse(args[0]));
            if(hwnd==IntPtr.Zero || hwnd!=GetForegroundWindow())return 0;
            var focus=AutomationElement.FocusedElement;
            if(focus==null || focus.Current.IsPassword || focus.Current.ControlType==ControlType.Edit)return 0;
            var root=AutomationElement.FromHandle(hwnd);
            var doc=root.FindFirst(TreeScope.Descendants,new AndCondition(
                new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Document),
                new PropertyCondition(AutomationElement.IsOffscreenProperty,false)));
            if(doc==null || doc.Current.IsPassword || hwnd!=GetForegroundWindow())return 0;
            var pattern=(TextPattern)doc.GetCurrentPattern(TextPattern.Pattern);
            var ranges=pattern.GetVisibleRanges();
            if(ranges.Length>0 && hwnd==GetForegroundWindow())
                {
                    string text=ranges[0].GetText(1200);
                    if(Has(text,"password|验证码|账户|密码|私钥|密钥|登录|sign in|信用卡|银行|支付")) return 0;
                    Console.InputEncoding=System.Text.Encoding.UTF8;
                    string line;
                    int index=0;
                    while((line=Console.ReadLine())!=null){
                        if(line.Length>0 && text.IndexOf(line,StringComparison.OrdinalIgnoreCase)>=0){
                            Console.Write(index);break;
                        }
                        index++;
                    }
                }
        } catch(Exception) {return 2;}
        return 0;
    }
}
