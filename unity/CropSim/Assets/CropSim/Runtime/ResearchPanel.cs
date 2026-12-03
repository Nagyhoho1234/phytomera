using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Runtime.CompilerServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using CropSim.Core;
using CropSim.Native;
using UnityEngine;
using UnityEngine.UIElements;

[assembly: InternalsVisibleTo("CropSim.Tests.EditMode")]

namespace CropSim.Runtime
{
    internal sealed class ResearchPanel : VisualElement, IDisposable
    {
        internal const string ExampleFilename = "ctrlplant-ref-d1s1-dat80-depth1.csrun.gz";
        const string RunA = "Run A";
        const string RunB = "Run B";
        const string Compare = "Compare A and B";
        const string Missing = "Unavailable";
        static readonly CultureInfo Invariant = CultureInfo.InvariantCulture;
        static readonly Color Line = new Color(.22f, .31f, .40f);
        static readonly Color Muted = new Color(.66f, .75f, .82f);
        readonly string _outputDirectory;
        readonly string _examplePath;
        readonly string _runtimeDirectory;
        readonly ResearchExecutionPanel _executionPanel;
        readonly ResearchContinuationPanel _continuationPanel;
        readonly Label _status = Note("");
        readonly Label _comparisonNote = Note("");
        readonly Label _overview = Note("");
        readonly Button _example = new Button { text = "Open 80-day tomato example", name = "research-load-example" };
        readonly Foldout _imports = new Foldout { name = "research-import-settings", text = "Import runs and inspect provenance", value = false };
        readonly VisualElement _welcome = new VisualElement { name = "research-welcome", style = { display = DisplayStyle.Flex } };
        readonly VisualElement _viewportPrompt = new VisualElement { name = "research-viewport-prompt" };
        readonly VisualElement _viewport = new VisualElement { name = "research-viewport" };
        readonly Button _cancelImport = new Button { text = "Cancel import", name = "research-cancel-import" };
        readonly VisualElement _controls = new VisualElement { name = "research-run-controls" };
        readonly DropdownField _view = new DropdownField("View") { name = "research-view" };
        readonly DropdownField _detailSlot = new DropdownField("Inspect records from", new List<string> { RunA, RunB }, 0)
            { name = "research-detail-slot" };
        readonly SliderInt _days = new SliderInt(0, 0)
            { name = "research-day", showInputField = true };
        readonly Label _dayLabel = Note("");
        readonly Button _playButton = new Button { text = "Play", name = "research-play" };
        readonly Button _previous = new Button { text = "Previous day", name = "research-previous-day" };
        readonly Button _next = new Button { text = "Next day", name = "research-next-day" };
        readonly IVisualElementScheduledItem _playback;
        readonly VisualElement _metrics = new VisualElement();
        readonly VisualElement _events = new VisualElement();
        readonly ListView _inventory = new ListView { name = "research-inventory", fixedItemHeight = 61,
            virtualizationMethod = CollectionVirtualizationMethod.DynamicHeight };
        readonly Label _inventoryCount = Note("");
        readonly Label[] _runSummaries = { Note("No run loaded."), Note("No run loaded.") };
        readonly Label[] _runEvidence = { Note(""), Note("") };
        readonly Button[] _loadButtons = new Button[2];
        readonly string[] _loadedPaths = new string[2];
        readonly string[] _executedScenarioHashes = new string[2];
        readonly ResearchRunMetadata[] _parentCheckpoints = new ResearchRunMetadata[2];
        readonly ResearchRun[] _runs = new ResearchRun[2];
        ResearchRunComparison _comparison;
        CancellationTokenSource _import;
        CancellationTokenSource _execution;
        Task<ResearchExecution> _preparing;
        bool _continuing;
        bool _disposed;
        bool _refreshing;
        bool _playing;

        public ResearchPanel(Action returnToSimulation, string outputDirectory, string examplePath = null)
        {
            _outputDirectory = outputDirectory;
            _examplePath = examplePath ?? BundledExamplePath();
            name = "research-panel";
            AddToClassList("research");

            var header = Row();
            header.AddToClassList("research-header");
            var titles = new VisualElement { style = { flexGrow = 1 } };
            titles.Add(Heading("Research runs", 23));
            titles.Add(Note(ResearchRunMetadata.EvidenceLabel));
            header.Add(titles);
            header.Add(new Button(returnToSimulation) { text = "Back to simulation", name = "close-research" });
            Add(header);

            var workspace = Row();
            workspace.AddToClassList("research-workspace");
            var page = new ScrollView { name = "research-sidebar" };
            page.AddToClassList("research-sidebar");
            workspace.Add(page);
            _viewport.AddToClassList("research-viewport");
            workspace.Add(_viewport);
            Add(workspace);

            var hasExample = _examplePath != null && File.Exists(_examplePath);
            _welcome.AddToClassList("research-card");
            _welcome.Add(Heading("Choose a run", 19));
            _welcome.Add(Note(hasExample
                ? "Follow a Twiggy Red tomato from transplant through day 80, or import a committed CropSim run."
                : "Import a committed CropSim run to explore its recorded days."));
            _example.AddToClassList("cropsim-primary");
            _example.style.display = hasExample ? DisplayStyle.Flex : DisplayStyle.None;
            _example.clicked += () => _ = LoadExampleAsync();
            _welcome.Add(_example);
            page.Add(_welcome);
            _viewportPrompt.AddToClassList("research-viewport-prompt");
            _viewportPrompt.Add(Heading("Plant view", 20));
            _viewportPrompt.Add(Note("Open a run to inspect its committed plant development."));
            _viewport.Add(_viewportPrompt);

            _cancelImport.clicked += CancelImport;
            _cancelImport.style.display = DisplayStyle.None;
            page.Add(_cancelImport);
            _status.name = "research-status";
            _status.AddToClassList("research-status");
            _status.style.display = DisplayStyle.None;
            page.Add(_status);
            page.Add(_controls);
            _runtimeDirectory = ResearchExecutionPanel.RuntimeDirectory();
            _executionPanel = new ResearchExecutionPanel((path, day) => _ = ExecuteScenarioAsync(path, day),
                CancelExecution, _runtimeDirectory, _outputDirectory, () => _runs,
                (path, day, digest) => _ = ExecuteScenarioAsync(path, day, digest));
            page.Add(_executionPanel);
            _continuationPanel = new ResearchContinuationPanel((slot, day) => _ = ContinueCheckpointAsync(slot, day),
                CancelExecution, _runtimeDirectory, _outputDirectory);
            page.Add(_continuationPanel);
            RegisterCallback<DetachFromPanelEvent>(ev => { if (ev.target == this) CancelExecution(); });
            _imports.AddToClassList("research-section");
            _imports.Add(Note("Load a local .csrun or .csrun.gz bundle."));
            for (int slot = 0; slot < _runs.Length; slot++) _imports.Add(BuildSlot(slot));
            _imports.Add(_comparisonNote);
            page.Add(_imports);
            _imports.value = !hasExample;

            _view.RegisterValueChangedCallback(_ => RefreshView(resetDay: false));
            _detailSlot.RegisterValueChangedCallback(_ => ShowDay());
            _days.RegisterValueChangedCallback(_ => { if (!_refreshing) ShowDay(); });
            _overview.name = "research-overview";
            _overview.AddToClassList("research-overview");
            _controls.Add(_overview);
            _controls.Add(_view);
            _controls.Add(_detailSlot);
            var timeline = new VisualElement { name = "research-timeline" };
            timeline.AddToClassList("research-card");
            _dayLabel.name = "research-day-caption";
            _dayLabel.AddToClassList("research-day-caption");
            timeline.Add(_dayLabel);
            _days.tooltip = "Days after transplant (DAT)";
            timeline.Add(_days);
            var step = Row();
            step.AddToClassList("research-actions");
            _playButton.clicked += TogglePlayback;
            _playback = schedule.Execute(PlaybackTick).Every(250);
            _playback.Pause();
            step.Add(_playButton);
            _previous.clicked += () => _days.value = Math.Max(0, Day - 1);
            _next.clicked += () => _days.value = Math.Min(LastVisibleDay, Day + 1);
            step.Add(_previous);
            step.Add(_next);
            timeline.Add(step);
            _controls.Add(timeline);
            var metrics = new Foldout { text = "Daily metrics and ledger", value = false };
            metrics.AddToClassList("research-section");
            metrics.Add(_metrics);
            _controls.Add(metrics);

            var exportSection = new Foldout { text = "Export this day", value = false };
            exportSection.AddToClassList("research-section");
            var exports = Row();
            exports.AddToClassList("research-actions");
            exports.Add(new Button(() => Export(organRecords: false, copy: true)) { text = "Copy displayed DAT TSV" });
            exports.Add(new Button(() => Export(organRecords: false, copy: false)) { text = "Save displayed DAT TSV" });
            exports.Add(new Button(() => Export(organRecords: true, copy: false)) { text = "Save organ and event TSV" });
            exportSection.Add(exports);
            _controls.Add(exportSection);

            var records = new Foldout { text = "Native inventory and events", value = false };
            records.AddToClassList("research-section");
            records.Add(_events);
            records.Add(_inventoryCount);
            _inventory.style.height = 256;
            _inventory.selectionType = SelectionType.None;
            _inventory.makeItem = () => Note("");
            _inventory.bindItem = (element, index) =>
            {
                var organ = (ResearchOrgan)_inventory.itemsSource[index];
                var label = (Label)element;
                label.text = OrganText(organ);
                label.tooltip = label.text;
            };
            records.Add(_inventory);
            _controls.Add(records);
            _controls.style.display = DisplayStyle.None;
        }

        internal static string BundledExamplePath()
        {
#if UNITY_EDITOR
            return Path.Combine(NativePaths.RepoRoot, "tests", "data", "single_plant", "research", ExampleFilename);
#else
            return Path.Combine(NativePaths.ProjectRoot, "examples", "research", ExampleFilename);
#endif
        }

        internal VisualElement Viewport => _viewport;

        /// <summary>The application shell owns the shared day slider and play controls; the built-in card stays in the tree for probes.</summary>
        internal void UseSharedPlayback(bool shared)
        {
            var card = this.Q("research-timeline");
            if (card != null) card.style.display = shared ? DisplayStyle.None : DisplayStyle.Flex;
        }
        internal event Action<ResearchDay, ResearchRunMetadata> DisplayedDayChanged;
        internal ResearchDay DisplayedDay => _runs[SelectedSlot]?.Days[Day];

        internal Task<bool> LoadExampleAsync() => ImportAsync(0, _examplePath);

        void SetStatus(string text, bool error = false)
        {
            _status.text = text;
            _status.EnableInClassList("research-status-error", error);
            _status.style.display = string.IsNullOrEmpty(text) ? DisplayStyle.None : DisplayStyle.Flex;
        }

        VisualElement BuildSlot(int slot)
        {
            string letter = slot == 0 ? "A" : "B";
            var card = new VisualElement();
            card.AddToClassList("research-card");

            card.Add(Heading("Run " + letter, 17));
            var path = new TextField { name = "research-path-" + letter, tooltip = "Bundle path for run " + letter };
            card.Add(Note("Bundle path"));
            card.Add(path);
            _loadButtons[slot] = new Button(() => _ = ImportAsync(slot, path.value)) { text = "Load run " + letter };
            card.Add(_loadButtons[slot]);
            _runSummaries[slot].name = "research-summary-" + letter;
            card.Add(_runSummaries[slot]);
            var evidence = new Foldout { text = "Run provenance", value = false };
            evidence.Add(_runEvidence[slot]);
            card.Add(evidence);
            return card;
        }

        // Import a candidate off the UI thread, then swap only the requested slot on success.
        internal async Task<bool> ImportAsync(int slot, string path)
        {
            if (_disposed || _import != null || _execution != null) return false;
            using var operation = new CancellationTokenSource();
            _import = operation;
            SetOperationControls();
            _cancelImport.SetEnabled(true);
            _cancelImport.style.display = DisplayStyle.Flex;
            string name = slot == 0 ? RunA : RunB;
            SetStatus("Reading " + name + "…");
            try
            {
                if (string.IsNullOrWhiteSpace(path)) throw new ArgumentException("Enter a bundle path.");
                string absolutePath = Path.GetFullPath(path.Trim().Trim('"'));
                ResearchRun run = await Task.Run(() => ResearchRunImporter.Load(absolutePath, operation.Token));
                operation.Token.ThrowIfCancellationRequested();
                if (_disposed) return false;
                ShowLoadedRun(slot, absolutePath, run);
                SetStatus("");
                return true;
            }
            catch (Exception error) when (error is IOException || error is InvalidDataException ||
                error is UnauthorizedAccessException || error is ArgumentException || error is NotSupportedException)
            {
                if (!_disposed) SetStatus(name + " load failed. " + error.Message, error: true);
                return false;
            }
            catch (OperationCanceledException) when (operation.IsCancellationRequested)
            {
                if (!_disposed) SetStatus(name + " import cancelled.");
                return false;
            }
            finally
            {
                _import = null;
                if (!_disposed)
                {
                    _cancelImport.style.display = DisplayStyle.None;
                    SetOperationControls();
                }
            }
        }

        internal void CancelImport()
        {
            if (_import == null) return;
            _import.Cancel();
            _cancelImport.SetEnabled(false);
        }

        internal Task<bool> ExecuteScenarioAsync(string path, string day, string expectedScenarioSha256 = null) =>
            ExecuteJobAsync(day, (target, token) => ResearchExecution.Prepare(_runtimeDirectory, path,
                target, _outputDirectory, token, expectedScenarioSha256));

        internal Task<bool> ContinueCheckpointAsync(int slot, string day)
        {
            var checkpoint = _runs[slot];
            string path = _loadedPaths[slot];
            return ExecuteJobAsync(day, (target, token) => ResearchExecution.PrepareContinuation(_runtimeDirectory, path,
                checkpoint, target, _outputDirectory, token), checkpoint?.Metadata, continuing: true);
        }

        async Task<bool> ExecuteJobAsync(string day, Func<int, CancellationToken, ResearchExecution> prepare,
            ResearchRunMetadata parent = null, bool continuing = false)
        {
            if (_disposed || _import != null || _execution != null) return false;
            using var operation = new CancellationTokenSource();
            _execution = operation;
            _continuing = continuing;
            Foldout settings = continuing ? _continuationPanel : (Foldout)_executionPanel;
            settings.value = true;
            SetOperationControls();
            try
            {
                int target = ResearchExecution.ReadRequestedDay(day);
                SetStatus(continuing && parent != null
                    ? $"Replaying checkpoint DAT {parent.CommittedDay} and validating continuation through DAT {target}…"
                    : "Running and validating native research through DAT " + target + "…");
                _preparing = Task.Run(() => prepare(target, operation.Token));
                using var result = await _preparing;
                operation.Token.ThrowIfCancellationRequested();
                if (_disposed) return false;
                _preparing = Task.Run(() =>
                {
                    try
                    {
                        result.VerifyForCommit(operation.Token);
                        return result;
                    }
                    catch
                    {
                        result.Dispose();
                        throw;
                    }
                });
                await _preparing;
                operation.Token.ThrowIfCancellationRequested();
                if (_disposed) return false;
                string bundle = result.Commit(operation.Token);
                ShowLoadedRun(0, bundle, result.Run, result.ScenarioSha256, parent);
                settings.value = false;
                SetStatus((continuing ? "Checkpoint DAT " + parent.CommittedDay + " · " : "")
                    + "Requested DAT " + target + " · Run A committed DAT " + result.Run.Metadata.CommittedDay
                    + " of " + result.Run.Metadata.ForcingHorizon + ". Saved " + bundle);
                return true;
            }
            catch (OperationCanceledException) when (operation.IsCancellationRequested)
            {
                if (!_disposed) SetStatus(continuing ? "Checkpoint continuation cancelled." : "Research run cancelled.");
                return false;
            }
            catch (Exception error) when (error is IOException || error is InvalidDataException || error is UnauthorizedAccessException
                || error is ArgumentException || error is InvalidOperationException || error is NotSupportedException)
            {
                if (!_disposed) SetStatus((continuing ? "Checkpoint continuation failed. " : "Research run failed. ")
                    + error.Message, error: true);
                return false;
            }
            finally
            {
                _execution = null;
                _preparing = null;
                _continuing = false;
                if (!_disposed) SetOperationControls();
            }
        }

        internal void CancelExecution()
        {
            if (_execution == null || _execution.IsCancellationRequested) return;
            if (_continuing) _continuationPanel.MarkCancelling();
            else _executionPanel.MarkCancelling();
            if (!_disposed) SetStatus("Cancelling the native research run…");
            try { _execution.Cancel(); }
            catch (AggregateException error)
            {
                Debug.LogError("[CropSim] Cancelling native research: " + error.Flatten());
                if (!_disposed) SetStatus("Could not stop the native research process. " + error.GetBaseException().Message, error: true);
            }
        }

        void SetOperationControls()
        {
            bool ready = _import == null && _execution == null;
            foreach (var button in _loadButtons) button.SetEnabled(ready);
            _example.SetEnabled(ready);
            _executionPanel.SetBusy(_import != null || _continuing, _execution != null && !_continuing);
            _continuationPanel.SetBusy(!ready, _continuing);
        }

        void ShowLoadedRun(int slot, string path, ResearchRun run, string executedScenarioHash = null,
            ResearchRunMetadata parent = null)
        {
            _runs[slot] = run;
            _loadedPaths[slot] = path;
            _executedScenarioHashes[slot] = executedScenarioHash;
            _parentCheckpoints[slot] = parent;
            _executionPanel.RefreshCommittedRuns();
            _continuationPanel.Refresh(_runs);
            ShowRun(slot);
            RefreshComparison();
            bool first = _view.choices.Count == 0;
            bool focus = executedScenarioHash != null || parent != null;
            if (focus) _view.SetValueWithoutNotify(slot == 0 ? RunA : RunB);
            RefreshView(resetDay: first || focus);
            _welcome.style.display = DisplayStyle.None;
            _viewportPrompt.style.display = DisplayStyle.None;
            _imports.value = false;
        }

        internal string Status => _status.text;
        internal int Day => _days.value;
        internal int LastVisibleDay => _days.highValue;
        internal bool IsPlaying => _playing;
        internal ResearchRun RunFor(int slot) => _runs[slot];
        internal string PathFor(int slot) => _loadedPaths[slot];
        internal string ExecutedScenarioHashFor(int slot) => _executedScenarioHashes[slot];

        internal bool SelectComparison()
        {
            if (_comparison == null) return false;
            _view.SetValueWithoutNotify(Compare);
            RefreshView(resetDay: false);
            return true;
        }

        internal void SelectDay(int day)
        {
            if (day < 0 || day > LastVisibleDay) throw new ArgumentOutOfRangeException(nameof(day),
                "Choose a committed DAT between 0 and " + LastVisibleDay + ".");
            _days.SetValueWithoutNotify(day);
            ShowDay();
        }

        internal void SelectRecordSlot(int slot)
        {
            _detailSlot.SetValueWithoutNotify(slot == 0 ? RunA : RunB);
            ShowDay();
        }

        internal void TogglePlayback()
        {
            if (_playing)
            {
                PausePlayback();
                return;
            }
            if (LastVisibleDay == 0) return;
            if (Day == LastVisibleDay) SelectDay(0);
            _playing = true;
            _playButton.text = "Pause";
            _playback.Resume();
        }

        internal void PausePlayback()
        {
            _playing = false;
            _playButton.text = "Play";
            _playback.Pause();
        }

        internal void PlaybackTick()
        {
            if (!_playing) return;
            if (Day < LastVisibleDay) SelectDay(Day + 1);
            if (Day == LastVisibleDay) PausePlayback();
        }

        void ShowRun(int slot)
        {
            var data = _runs[slot].Metadata;
            string caseLabel = string.IsNullOrEmpty(data.CaseId) ? "" : data.CaseId + " · ";
            _runSummaries[slot].text = caseLabel + data.ModelProfile + " v" + data.ProfileVersion
                + "\nCommitted DAT 0–" + data.CommittedDay + " of " + data.ForcingHorizon
                + " · Subdivision depth " + data.SubdivisionDepth;
            if (data.DemandRule != null && data.SourceRule != null)
                _runSummaries[slot].text += "\nDemand  " + data.DemandRule + "\nSource  " + data.SourceRule;
            _runEvidence[slot].text = "Path  " + _loadedPaths[slot]
                + "\nFormat  " + data.Format + "\nParameter set  " + data.ParameterSet + "\nLight mode  " + data.LightMode
                + "\nDeclared case SHA-256  " + Available(data.CaseSha256)
                + "\nDeclared build  " + Available(data.BuildIdentity) + "\nDeclared hash policy  " + Available(data.HashPolicy)
                + "\nDeclared base revision  " + Available(data.BaseRevision)
                + "\nDeclared base file SHA-256  " + Available(data.BaseFileSha256)
                + "\nComputed file SHA-256  " + data.FileSha256 + "\nComputed payload SHA-256  " + data.PayloadSha256
                + "\nDeclared scenario provenance  " + Available(data.Provenance);
            if (_executedScenarioHashes[slot] != null)
                _runEvidence[slot].text += "\nComputed executed scenario file SHA-256  " + _executedScenarioHashes[slot];
            if (_parentCheckpoints[slot] is ResearchRunMetadata checkpoint)
                _runEvidence[slot].text += "\nContinued from DAT " + checkpoint.CommittedDay
                    + "\nCheckpoint file SHA-256  " + checkpoint.FileSha256
                    + "\nCheckpoint payload SHA-256  " + checkpoint.PayloadSha256;
        }

        void RefreshComparison()
        {
            _comparison = null;
            _comparisonNote.text = "";
            if (_runs[0] == null || _runs[1] == null) return;
            try
            {
                _comparison = ResearchRunComparison.Create(_runs[0], _runs[1]);
                _comparisonNote.text = "A/B shows descriptive differences at shared DAT. "
                    + "DAT alignment uses the recorded transplant day.";
                if (_comparison.Differences.Count > 0)
                    _comparisonNote.text += "\n" + string.Join("\n", _comparison.Differences);
            }
            catch (ArgumentException error)
            {
                _comparisonNote.text = "Comparison unavailable. " + error.Message;
            }
        }

        bool Comparing => _view.value == Compare && _comparison != null;
        int SelectedSlot => _view.value == RunB || Comparing && _detailSlot.value == RunB ? 1 : 0;

        void RefreshView(bool resetDay)
        {
            var choices = new List<string>();
            if (_runs[0] != null) choices.Add(RunA);
            if (_runs[1] != null) choices.Add(RunB);
            if (_comparison != null) choices.Add(Compare);
            _view.choices = choices;
            if (choices.Count == 0) return;
            if (!choices.Contains(_view.value)) _view.SetValueWithoutNotify(choices[0]);
            PausePlayback();
            _controls.style.display = DisplayStyle.Flex;
            _view.style.display = choices.Count > 1 ? DisplayStyle.Flex : DisplayStyle.None;
            _detailSlot.style.display = Comparing ? DisplayStyle.Flex : DisplayStyle.None;
            int day = _days.value;
            _refreshing = true;
            try
            {
                _days.highValue = Comparing ? _comparison.Days.Count - 1 : _runs[SelectedSlot].Days.Count - 1;
                _days.SetValueWithoutNotify(resetDay ? _days.highValue : Math.Min(day, _days.highValue));
                _playButton.SetEnabled(_days.highValue > 0);
            }
            finally { _refreshing = false; }
            ShowDay();
        }

        void ShowDay()
        {
            int dat = _days.value;
            _dayLabel.text = dat == 0 ? "DAT 0 · Transplant snapshot" : "DAT " + dat + " · Closing snapshot";
            _previous.SetEnabled(dat > 0);
            _next.SetEnabled(dat < LastVisibleDay);
            var data = _runs[SelectedSlot].Metadata;
            string slot = SelectedSlot == 0 ? RunA : RunB;
            _overview.text = slot + "  ·  " + (string.IsNullOrEmpty(data.CaseId) ? data.ModelProfile : data.CaseId)
                + "\nCommitted DAT 0–" + LastVisibleDay + "  ·  Subdivision depth " + data.SubdivisionDepth;
            _metrics.Clear();
            if (Comparing)
            {
                var pair = _comparison.Days[dat];
                _metrics.Add(Note("Declared native state hash A  " + Available(pair.Left.StateHash)
                    + "\nDeclared native state hash B  " + Available(pair.Right.StateHash)));
                ShowMetrics(pair.Left, pair.Right);
            }
            else
            {
                var day = _runs[SelectedSlot].Days[dat];
                _metrics.Add(Note("Declared native state hash  " + Available(day.StateHash)));
                ShowMetrics(day, null);
            }
            ShowRecords();
            DisplayedDayChanged?.Invoke(DisplayedDay, data);
        }

        void ShowMetrics(ResearchDay a, ResearchDay b)
        {
            void Metric(string title, Func<ResearchDay, double?> select)
            {
                double? first = select(a), second = b == null ? null : select(b);
                var row = Row();
                row.Add(Cell(title, true));
                row.Add(Cell(Number(first)));
                if (b != null)
                {
                    row.Add(Cell(Number(second)));
                    row.Add(Cell(Number(second - first)));
                }
                _metrics.Add(row);
            }
            var heading = Row();
            heading.style.borderBottomColor = Line;
            heading.style.borderBottomWidth = 1;
            heading.Add(Cell("Measure per plant", true));
            heading.Add(Cell(b == null ? _view.value : "A"));
            if (b != null)
            {
                heading.Add(Cell("B"));
                heading.Add(Cell("B − A"));
            }
            _metrics.Add(heading);
            Metric("Plant thermal age (°C d)", d => d.PlantAgeDegreeDays);
            Metric("Attached structure (mg dry matter)", d => d.AttachedStructuralDmMg);
            Metric("Root (mg dry matter)", d => d.AttachedRootDmMg);
            Metric("Stem (mg dry matter)", d => d.AttachedStemDmMg);
            Metric("Foliage (mg dry matter)", d => d.AttachedLeafDmMg);
            Metric("Truss support (mg dry matter)", d => d.AttachedTrussSupportDmMg);
            Metric("Attached fruit (mg dry matter)", d => d.AttachedFruitDmMg);
            Metric("Attached fruit (count)", d => d.AttachedFruitCount);
            Metric("Ripe attached fruit (count)", d => d.RipeAttachedFruitCount);
            Metric("Closing reserve (mg CH₂O)", d => d.ReserveCh2OMg);
            if (a.Flux == null)
            {
                _metrics.Add(Note("DAT 0 is the initialized transplant. Daily ledger and events start at DAT 1."));
                return;
            }

            _metrics.Add(Heading("Daily ledger", 16));
            Metric("Gross substrate (mg CH₂O)", d => d.Flux?.GrossCh2OMg);
            Metric("Maintenance requested (mg CH₂O)", d => d.Flux?.MaintenanceRequestedCh2OMg);
            Metric("Maintenance paid (mg CH₂O)", d => d.Flux?.MaintenancePaidCh2OMg);
            Metric("Maintenance unpaid (mg CH₂O)", d => d.Flux?.MaintenanceUnpaidCh2OMg);
            Metric("Allocation (mg CH₂O)", d => d.Flux?.AllocationCh2OMg);
            Metric("Structural gain (mg dry matter)", d => d.Flux?.StructuralGainDmMg);
            Metric("Exported structure (mg dry matter)", d => d.Flux?.ExportedStructuralDmMg);
            Metric("Exported reserve (mg CH₂O)", d => d.Flux?.ExportedReserveCh2OMg);
        }

        void ShowRecords()
        {
            var day = _runs[SelectedSlot].Days[_days.value];
            _events.Clear();
            _events.Add(Heading("Recorded events · DAT " + day.Day, 15));
            if (day.Events.Count == 0) _events.Add(Note(day.Day == 0 ? "No day ledger at transplant." : "No recorded events."));
            foreach (var record in day.Events)
            {
                _events.Add(Note(record.Kind + " · organ " + record.OrganId
                    + " · structure export " + Number(record.ExportedStructuralDmMg) + " mg dry matter"
                    + " · reserve export " + Number(record.ExportedReserveCh2OMg) + " mg CH₂O"));
            }
            _inventoryCount.text = "Organ records · " + day.Organs.Count + " issued IDs";
            _inventory.itemsSource = new List<ResearchOrgan>(day.Organs);
            _inventory.Rebuild();
        }

        static string OrganText(ResearchOrgan organ)
        {
            string life = organ.Attached ? (organ.Ripe ? "Attached, ripe" : "Attached") : "Removed DAT " + organ.RemovalDay;
            return "#" + organ.Id + "  " + organ.Kind + " · " + life + " · born DAT " + organ.BirthDay
                + "\nParent " + organ.ParentId + " · axis " + organ.AxisId + " · rank " + organ.Rank + " · slot " + organ.Slot
                + "\nThermal age " + Number(organ.AgeDegreeDays) + " °C d · stock " + Number(organ.StructuralDmMg)
                + " mg dry matter · export " + Number(organ.ExportedStructuralDmMg) + " mg dry matter";
        }

        internal string Export(bool organRecords, bool copy = false)
        {
            int dat = _days.value;
            string slot = SelectedSlot == 0 ? "A" : "B";
            string category = organRecords ? slot + "-organs-events" : Comparing ? "AB-daily" : slot + "-daily";
            try
            {
                string tsv = organRecords ? ResearchRunExport.OrganTsv(_runs[SelectedSlot], dat)
                    : Comparing ? ResearchRunExport.ComparisonTsv(_comparison, dat) : ResearchRunExport.DailyTsv(_runs[SelectedSlot], dat);
                if (copy)
                {
                    GUIUtility.systemCopyBuffer = tsv;
                    SetStatus("Copied displayed DAT " + dat + " with run provenance.");
                    return null;
                }
                string directory = Path.Combine(_outputDirectory, "research");
                Directory.CreateDirectory(directory);
                string filename = category + "-DAT" + dat + "-" + Guid.NewGuid().ToString("N") + ".tsv";
                string destination = Path.Combine(directory, filename);
                string temporary = destination + ".part";
                try
                {
                    File.WriteAllText(temporary, tsv, new UTF8Encoding(false));
                    File.Move(temporary, destination);
                }
                finally
                {
                    if (File.Exists(temporary)) File.Delete(temporary);
                }
                SetStatus("Saved " + destination);
                return destination;
            }
            catch (Exception error) when (error is IOException || error is UnauthorizedAccessException || error is ArgumentException)
            {
                SetStatus("Export failed. " + error.Message, error: true);
                return null;
            }
        }

        static string Number(double? value) => value?.ToString("G9", Invariant) ?? "—";
        static string Available(string value) => string.IsNullOrEmpty(value) ? Missing : value;
        static VisualElement Row() => new VisualElement { style = { flexDirection = FlexDirection.Row } };
        static Label Note(string text) => new Label(text) { enableRichText = false, style = { color = Muted, whiteSpace = WhiteSpace.Normal, marginBottom = 3 } };
        static Label Heading(string text, int size) => new Label(text)
            { style = { fontSize = size, unityFontStyleAndWeight = FontStyle.Bold, marginTop = 5, marginBottom = 4 } };
        static Label Cell(string text, bool measure = false)
        {
            var cell = Note(text);
            cell.style.flexBasis = 0;
            cell.style.flexGrow = measure ? 2 : 1;
            cell.style.paddingRight = 8;
            return cell;
        }

        public void Dispose()
        {
            _disposed = true;
            _import?.Cancel();
            CancelExecution();
            // The async UI continuation may no longer run when the player is quitting.
            // Wait only on the cancellable worker, then dispose any result it already prepared.
            if (_preparing != null)
            {
                try { _preparing.GetAwaiter().GetResult().Dispose(); }
                catch (OperationCanceledException) { }
                catch (Exception error) { Debug.LogWarning("[CropSim] Research shutdown: " + error.Message); }
            }
            PausePlayback();
        }
    }
}
