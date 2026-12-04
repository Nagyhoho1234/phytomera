using System.Collections.Generic;
using System.Runtime.CompilerServices;
using CropSim.Core;
using UnityEngine.UIElements;

namespace CropSim.Runtime
{
    /// <summary>
    /// Presents the English strings built all over the panels in Hungarian. It walks the visual tree, never touches
    /// text-field contents, and remembers what it wrote so a later English rebuild of the same element is translated again.
    /// The panels keep their English identifiers; only what the user reads changes.
    /// </summary>
    internal static class UiLocalizer
    {
        sealed class Entry { public string English, Shown; }
        static readonly ConditionalWeakTable<VisualElement, Entry> Texts = new ConditionalWeakTable<VisualElement, Entry>();
        static readonly ConditionalWeakTable<VisualElement, Entry> Tips = new ConditionalWeakTable<VisualElement, Entry>();
        static readonly ConditionalWeakTable<VisualElement, IVisualElementScheduledItem> Jobs = new ConditionalWeakTable<VisualElement, IVisualElementScheduledItem>();
        static readonly ConditionalWeakTable<VisualElement, object> Guarded = new ConditionalWeakTable<VisualElement, object>();
        static readonly ConditionalWeakTable<VisualElement, object> Wrapped = new ConditionalWeakTable<VisualElement, object>();

        public static void Start(VisualElement root, string language)
        {
            Current = language;
            if (Jobs.TryGetValue(root, out var running)) { running.Pause(); Jobs.Remove(root); }
            if (language != "hu") { Restore(root); return; }
            // Changing a label's text raises a bubbling ChangeEvent<string>. The fields' own handlers would read it as an edit of the
            // field value, so such events from plain text elements are stopped before they reach any field.
            if (!Guarded.TryGetValue(root, out _))
            {
                Guarded.Add(root, new object());
                root.RegisterCallback<ChangeEvent<string>>(e => { if (e.target is TextElement text && !text.ClassListContains("unity-base-text-field__input")) e.StopPropagation(); }, TrickleDown.TrickleDown);
            }
            Jobs.Add(root, root.schedule.Execute(() => Apply(root, language)).Every(100));
            Apply(root, language);
        }

        static string Current = "en";

        /// <summary>Puts back the English text of every element this class translated (the language was switched to English).</summary>
        static void Restore(VisualElement element)
        {
            if (element is TextElement text && Texts.TryGetValue(element, out var entry) && entry.Shown == text.text) text.text = entry.English;
            if (Tips.TryGetValue(element, out var tip) && tip.Shown == element.tooltip) element.tooltip = tip.English;
            if (element is DropdownField dropdown) dropdown.SetValueWithoutNotify(dropdown.value);
            for (int i = 0; i < element.hierarchy.childCount; i++) Restore(element.hierarchy[i]);
        }

        public static void Apply(VisualElement element, string language)
        {
            if (element == null || language != "hu") return;
            if (element.ClassListContains("unity-base-text-field__input")) return;
            if (element is TextElement text && !(element is TextField)) Translate(text, language);
            if (!string.IsNullOrEmpty(element.tooltip)) TranslateTooltip(element, language);
            if (element is DropdownField dropdown) WrapDropdown(dropdown, language);
            int count = element.hierarchy.childCount;
            for (int i = 0; i < count && i < element.hierarchy.childCount; i++) Apply(element.hierarchy[i], language);
        }

        // Stored parameter and evidence records ("[E] /path · note", "name = value") are data from the model files, not interface text.
        static readonly System.Text.RegularExpressions.Regex Record = new System.Text.RegularExpressions.Regex(@"^(\[[MELD?]\] /|[a-z][a-z0-9_]* = )", System.Text.RegularExpressions.RegexOptions.Compiled);
        static bool IsRecordText(string text) => Record.IsMatch(text);

        static void Translate(TextElement element, string language)
        {
            string current = element.text;
            if (string.IsNullOrEmpty(current) || IsRecordText(current)) return;
            if (Texts.TryGetValue(element, out var entry) && entry.Shown == current) return;
            string translated = UiText.Translate(current, language);
            if (entry == null) { entry = new Entry(); Texts.Add(element, entry); }
            entry.English = current; entry.Shown = translated;
            if (translated != current) element.text = translated;
        }

        static void TranslateTooltip(VisualElement element, string language)
        {
            string current = element.tooltip;
            if (Tips.TryGetValue(element, out var entry) && entry.Shown == current) return;
            string translated = UiText.Translate(current, language);
            if (entry == null) { entry = new Entry(); Tips.Add(element, entry); }
            entry.English = current; entry.Shown = translated;
            if (translated != current) element.tooltip = translated;
        }

        static void WrapDropdown(DropdownField dropdown, string language)
        {
            if (Wrapped.TryGetValue(dropdown, out _)) return;
            Wrapped.Add(dropdown, new object());
            var list = dropdown.formatListItemCallback;
            var selected = dropdown.formatSelectedValueCallback;
            dropdown.formatListItemCallback = value => UiText.Translate(list != null ? list(value) : value, Current);
            dropdown.formatSelectedValueCallback = value => UiText.Translate(selected != null ? selected(value) : value, Current);
            dropdown.SetValueWithoutNotify(dropdown.value);
        }
    }
}
