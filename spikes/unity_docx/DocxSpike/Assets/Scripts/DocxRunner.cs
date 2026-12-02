using System;
using System.IO;
using UnityEngine;
using CropSimSpike;

public static class DocxRunner
{
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Run()
    {
        if (Application.isEditor) return;
        string outPath = null;
        var args = Environment.GetCommandLineArgs();
        for (int i = 0; i < args.Length - 1; i++) if (args[i] == "-out") outPath = args[i + 1];
        if (outPath == null) { Debug.Log("DocxSpike: no -out argument, nothing to do"); return; }

        int code = 1;
        try
        {
            string backend =
#if ENABLE_IL2CPP
                "IL2CPP";
#else
                "Mono";
#endif
            Debug.Log("DocxSpike: backend=" + backend + " platform=" + Application.platform + " unity=" + Application.unityVersion);
            Debug.Log("DocxSpike: CurrentCulture=" + System.Globalization.CultureInfo.CurrentCulture.Name);
            var lines = SpikeDocx.CultureLines();
            foreach (var l in lines) Debug.Log("DocxSpike: " + l);
            var r = SpikeDocx.BuildAndValidate(outPath, lines);
            foreach (var m in r.ErrorMessages) Debug.Log("DocxSpike: ERROR " + m);
            Debug.Log("DocxSpike: file " + outPath + " bytes=" + r.FileBytes);
            Debug.Log("DocxSpike: build ms=" + r.BuildMs.ToString("F1", System.Globalization.CultureInfo.InvariantCulture)
                + " validate ms=" + r.ValidateMs.ToString("F1", System.Globalization.CultureInfo.InvariantCulture));
            Debug.Log("DocxSpike: validation errors: " + r.ValidationErrors);
            code = r.ValidationErrors == 0 ? 0 : 1;
        }
        catch (Exception e)
        {
            Debug.Log("DocxSpike: FAILED " + e);
            code = 1;
        }
        Debug.Log("DocxSpike: exit " + code);
        Application.Quit(code);
    }
}
