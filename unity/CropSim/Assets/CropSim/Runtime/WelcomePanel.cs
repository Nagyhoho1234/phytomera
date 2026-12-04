using System;
using System.IO;
using UnityEngine;
using UnityEngine.UIElements;

namespace CropSim.Runtime
{
    /// <summary>First-run welcome card: what the app is, what it is not, and two ways to start. Shown once per user (flag file in the
    /// persistent data folder); never in batch mode unless <c>-welcome</c> is passed (used for screenshots).</summary>
    internal sealed class WelcomePanel : VisualElement
    {
        public static string FlagPath => Path.Combine(Application.persistentDataPath, "welcome_seen.txt");

        public WelcomePanel(SimulationController owner, string language)
        {
            bool hu = language == "hu";
            string T(string en, string huText) => hu ? huText : en;
            name = "welcome";
            style.position = Position.Absolute;
            style.left = new Length(50, LengthUnit.Percent); style.top = new Length(50, LengthUnit.Percent);
            style.width = 600; style.marginLeft = -300; style.marginTop = -190;
            style.paddingLeft = style.paddingRight = 26; style.paddingTop = style.paddingBottom = 22;
            style.backgroundColor = new Color(.06f, .10f, .09f, .98f);
            style.borderTopWidth = style.borderBottomWidth = style.borderLeftWidth = style.borderRightWidth = 1;
            var border = new Color(.35f, .75f, .52f);
            style.borderTopColor = style.borderBottomColor = style.borderLeftColor = style.borderRightColor = border;

            Add(new Label(T("Welcome to CropSim", "Üdvözöljük a CropSim programban")) { style = { fontSize = 24, unityFontStyleAndWeight = FontStyle.Bold, marginBottom = 10 } });
            AddText(T("CropSim grows one virtual crop plant, day by day, from literature-derived models. Tomato is the main crop; potato and maize are also included.",
                      "A CropSim egyetlen virtuális növényt növeszt napról napra, szakirodalmi modellekből. A fő növény a paradicsom; burgonya és kukorica is elérhető."));
            AddText(T("Everything shown is simulated, not measured. The tomato yield comes from the Vanthoor (2011) model and is not calibrated to a cultivar.",
                      "Minden megjelenített adat szimulált, nem mért. A paradicsom termése a Vanthoor (2011) modellből származik, fajtára nincs kalibrálva."));
            AddText(T("Pick a crop, model profile and scenario in the top bar, press Run, then play, pause or scrub the days. Compare two runs in the sidebar; export tables, DOCX reports and growth videos from the bottom bar and the sidebar.",
                      "Válasszon növényt, modellprofilt és forgatókönyvet a felső sávban, nyomja meg a Futtatás gombot, majd játssza le, szüneteltesse vagy görgesse a napokat. Két futtatást az oldalsávban hasonlíthat össze; táblázat, DOCX-jelentés és növekedési videó az alsó sávból és az oldalsávból exportálható."));
            AddText(T("The Lessons menu holds short guided comparisons. The yield lesson is a good first look: a spring and a cooler greenhouse season for the same tomato.",
                      "A Leckék menü rövid, vezetett összehasonlításokat tartalmaz. A termésről szóló lecke jó első áttekintés: ugyanaz a paradicsom tavaszi és hűvösebb üvegházi szezonban."));

            var row = new VisualElement { style = { flexDirection = FlexDirection.Row, justifyContent = Justify.FlexEnd, marginTop = 14 } };
            var start = new Button(() => owner.CloseWelcome(false)) { text = T("Start exploring", "Kezdés") };
            var lesson = new Button(() => owner.CloseWelcome(true)) { text = T("Open the yield lesson", "A terméslecke megnyitása") };
            lesson.style.backgroundColor = new Color(.20f, .45f, .30f);
            row.Add(start); row.Add(lesson);
            Add(row);
        }

        void AddText(string text) => Add(new Label(text) { style = { whiteSpace = WhiteSpace.Normal, marginBottom = 8, fontSize = 14 } });

        public static void MarkSeen()
        {
            try { Directory.CreateDirectory(Application.persistentDataPath); File.WriteAllText(FlagPath, DateTime.UtcNow.ToString("o")); }
            catch (Exception exception) { Debug.LogWarning("[Welcome] Could not store the first-run flag: " + exception.Message); }
        }
    }
}
