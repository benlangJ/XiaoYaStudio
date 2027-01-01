using System;
using System.IO;
using System.Text;
using System.Globalization;
using System.Speech.Recognition;
using System.Speech.Synthesis;

class Listen40 {
    static int Main(string[] args) {
        Console.OutputEncoding=new UTF8Encoding(false);
        try {
            var language=CultureInfo.GetCultureInfo("zh-CN");
            using(var speech=new SpeechRecognitionEngine(language))
            using(var wave=new MemoryStream()){
                speech.LoadGrammar(new DictationGrammar());
                speech.InitialSilenceTimeout=TimeSpan.FromSeconds(7);
                speech.EndSilenceTimeout=TimeSpan.FromSeconds(.85);
                speech.EndSilenceTimeoutAmbiguous=TimeSpan.FromSeconds(1.25);
                if(args.Length==1 && args[0]=="test") {
                    using(var voice=new SpeechSynthesizer()){
                        voice.SelectVoiceByHints(VoiceGender.NotSet,VoiceAge.NotSet,0,language);
                        voice.SetOutputToWaveStream(wave);
                        voice.Speak("你好，今天天气怎么样");
                        voice.SetOutputToNull();
                    }
                    wave.Position=0;
                    speech.SetInputToWaveStream(wave);
                } else speech.SetInputToDefaultAudioDevice();
                Console.WriteLine("READY");
                Console.Out.Flush();
                var result=speech.Recognize();
                if(result==null || result.Text.Trim().Length==0)return 2;
                Console.WriteLine(result.Confidence.ToString(CultureInfo.InvariantCulture));
                Console.WriteLine(result.Text.Trim());
                return 0;
            }
        } catch(Exception ex) { Console.Error.WriteLine(ex.Message);return 3; }
    }
}