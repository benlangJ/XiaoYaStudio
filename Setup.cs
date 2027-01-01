using System;
using System.IO;
using System.IO.Compression;
using System.Windows.Forms;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Reflection;
using System.Text;
[assembly:AssemblyTitle("小芽 XiaoYa Studio 安装程序")]
[assembly:AssemblyVersion("4.4.1.0")]
class Setup {
    static void Extract(string dest,ProgressBar bar) {
        string temp=Path.GetTempFileName();
        try {
            using(var input=File.OpenRead(Application.ExecutablePath))
            using(var br=new BinaryReader(input)){
                input.Seek(-40,SeekOrigin.End);
                long len=br.ReadInt64();
                var digest=br.ReadBytes(32);
                if(len<=0 || len>input.Length-40)throw new InvalidDataException("安装包不完整");
                input.Seek(-40-len,SeekOrigin.End);
                using(var stream=File.Create(temp)){
                    var buf=new byte[1048576];
                    for(long rest=len;rest>0;){
                        int n=input.Read(buf,0,(int)Math.Min(rest,buf.Length));
                        if(n==0)throw new EndOfStreamException();
                        stream.Write(buf,0,n);rest-=n;
                        if(bar!=null){bar.Value=(int)(20*(len-rest)/len);Application.DoEvents();}
                    }
                    stream.Position=0;
                    using(var sha=SHA256.Create()){
                        if(!String.Equals(Convert.ToBase64String(sha.ComputeHash(stream)),Convert.ToBase64String(digest)))
                            throw new InvalidDataException("安装文件校验失败，请重新下载。");
                    }
                }
            }
            if(Directory.Exists(dest)||File.Exists(dest))throw new IOException("目标已存在，请选择新的目录。");
            string folder=dest+"-"+Guid.NewGuid().ToString("N")+".installing";
            Directory.CreateDirectory(folder);
            using(var zip=ZipFile.OpenRead(temp)){
                int i=0;
                foreach(var entry in zip.Entries){
                    string file=Path.GetFullPath(Path.Combine(folder,entry.FullName));
                    if(!file.StartsWith(folder+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new InvalidDataException();
                    Directory.CreateDirectory(Path.GetDirectoryName(file));
                    entry.ExtractToFile(file);
                    if(bar!=null){bar.Value=20+80*(++i)/zip.Entries.Count;Application.DoEvents();}
                }
            }
            Directory.Move(folder,dest);
        } finally {File.Delete(temp);}
    }
    [STAThread] static int Main(string[] args){
        bool test=args.Length==2 && args[0]=="--extract";
        try{
            Application.EnableVisualStyles();
            if(test){Extract(Path.GetFullPath(args[1]),null);return 0;}
            string target=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"XiaoYaStudio","4.4.1");
            if(!File.Exists(Path.Combine(target,"oc.py"))){
                if(MessageBox.Show("将为当前用户安装小芽 4.4.1，包含本地语音和训练组件。\n\n"+target+"\n\n请预留 2 GB 空间。继续安装吗？","小芽桌宠",MessageBoxButtons.OKCancel)!=DialogResult.OK)return 0;
                using(var form=new Form{Text="正在安装小芽 4.4.1",Width=430,Height=90,ControlBox=false,StartPosition=FormStartPosition.CenterScreen}){
                    var bar=new ProgressBar{Dock=DockStyle.Fill};form.Controls.Add(bar);form.Show();
                    Extract(target,bar);
                }
            }
            string exe=Path.Combine(target,@"runtime\pythonw.exe");
            string script="\""+Path.Combine(target,"oc.py")+"\"";
            dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
            string link=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),"小芽 4.4.1.lnk");
            if(!File.Exists(link)){
                dynamic shortcut=shell.CreateShortcut(link);
                shortcut.TargetPath=exe;shortcut.Arguments=script;shortcut.WorkingDirectory=target;shortcut.Save();
            }
            if(MessageBox.Show("小芽已安装。现在启动吗？\n\n"+target,"小芽桌宠",MessageBoxButtons.YesNo)==DialogResult.Yes)
                Process.Start(new ProcessStartInfo(exe,script){WorkingDirectory=target});
            return 0;
        }catch(Exception e){
            if(test)Console.Error.WriteLine(e.ToString());
            else MessageBox.Show(e.Message,"小芽安装失败");
            return 1;
        }
    }
}
