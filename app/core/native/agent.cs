// GlassForge managed agent. Runs inside the game's Mono runtime.
// The pipe thread only exchanges JSON lines; every Unity API call happens in Update().
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Pipes;
using System.Reflection;
using System.Text;
using System.Threading;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace GlassForge
{
    public class AgentBehaviour : MonoBehaviour
    {
        private void Awake()
        {
            DontDestroyOnLoad(base.gameObject);
        }

        private void Update()
        {
            Agent.Tick();
        }

        private void OnApplicationQuit()
        {
            Agent.Shutdown();
        }

        private void OnDestroy()
        {
            Agent.Shutdown();
        }
    }

    public static class Agent
    {
        private const string PipeName = "GlassForgeAgent-v3";
        private const string Version = "1.0.1";
        private static bool _started;
        private static volatile bool _connected;
        private static volatile bool _stopping;
        private static NamedPipeServerStream _server;
        private static Thread _pipeThread;
        private static readonly Queue<Pending> Queue = new Queue<Pending>();
        private static readonly object QueueLock = new object();
        private static readonly Dictionary<Type, Dictionary<string, FieldInfo>> FieldCache = new Dictionary<Type, Dictionary<string, FieldInfo>>();

        private static bool _infiniteStamina;
        private static bool _invisible;
        private static bool _bossGod;
        private static bool _powerLock;
        private static bool _moneyLock;
        private static bool _freezeTime;
        private static double _moneyFloor = 100000.0;
        private static float _speedMul = 1f;
        private static float _dayRate = 1f;
        private static string _lastError = "";
        private static long _ticks;
        private static long _commands;

        private static PlayerController _staminaPc;
        private static PlayerController _speedPc;
        private static float _walkBase;
        private static float _sprintBase;
        private static float _slowBase;
        private static bool _speedApplied;
        private static BossFightController _boss;
        private static bool _bossTouched;
        private static DayNightController _dayCtl;
        private static float _dayBase = 30f;
        private static bool _dayApplied;
        private static readonly Dictionary<int, float> PoliceCheckBase = new Dictionary<int, float>();

        private class Pending
        {
            public string Line;
            public string Response;
            public readonly ManualResetEvent Done = new ManualResetEvent(false);
        }

        public static void Start()
        {
            if (_started) return;
            _started = true;
            _stopping = false;
            Application.quitting += Shutdown;
            try
            {
                GameObject host = new GameObject("GlassForge.Agent");
                host.hideFlags = HideFlags.HideAndDontSave;
                UnityEngine.Object.DontDestroyOnLoad(host);
                host.AddComponent<AgentBehaviour>();
                _pipeThread = new Thread(PipeLoop);
                _pipeThread.IsBackground = true;
                _pipeThread.Name = "GlassForge.Agent.Pipe";
                _pipeThread.Start();
            }
            catch (Exception ex)
            {
                _started = false;
                _lastError = "start: " + ex.Message;
            }
        }

        public static void Shutdown()
        {
            _stopping = true;
            try { if (_server != null) _server.Dispose(); } catch (Exception) { }
            try
            {
                using (NamedPipeClientStream wake = new NamedPipeClientStream(".", PipeName, PipeDirection.InOut))
                {
                    wake.Connect(80);
                }
            }
            catch (Exception) { }
        }

        private static void PipeLoop()
        {
            while (!_stopping)
            {
                try
                {
                    using (NamedPipeServerStream server = new NamedPipeServerStream(PipeName, PipeDirection.InOut, 1, PipeTransmissionMode.Byte, PipeOptions.None))
                    {
                        _server = server;
                        server.WaitForConnection();
                        _connected = true;
                        using (StreamReader reader = new StreamReader(server, new UTF8Encoding(false), false, 4096, true))
                        using (StreamWriter writer = new StreamWriter(server, new UTF8Encoding(false), 4096, true))
                        {
                            writer.NewLine = "\n";
                            writer.AutoFlush = true;
                            string line;
                            while ((line = reader.ReadLine()) != null)
                            {
                                Pending p = new Pending();
                                p.Line = line;
                                lock (QueueLock) Queue.Enqueue(p);
                                p.Done.WaitOne();
                                try
                                {
                                    writer.WriteLine(p.Response ?? "{\"ok\":false,\"error\":\"no response\"}");
                                }
                                catch (IOException)
                                {
                                    break;
                                }
                            }
                        }
                    }
                }
                catch (Exception ex)
                {
                    if (_stopping) break;
                    _lastError = "pipe: " + ex.Message;
                    try { Thread.Sleep(150); } catch (Exception) { }
                }
                finally
                {
                    _server = null;
                    _connected = false;
                }
            }
        }

        public static void Tick()
        {
            _ticks++;
            if (!_connected)
            {
                if (_sessionTouched)
                {
                    ReleaseAll();
                    ResetWants();
                }
                return;
            }
            _sessionTouched = true;
            _lastError = "";
            DrainCommands();
            if (!_connected) return;
            try { ApplyMoney(); } catch (Exception e) { NoteError(e); }
            try { ApplyPower(); } catch (Exception e) { NoteError(e); }
            try { ApplyStamina(); } catch (Exception e) { NoteError(e); }
            try { ApplySpeed(); } catch (Exception e) { NoteError(e); }
            try { ApplyInvisibility(); } catch (Exception e) { NoteError(e); }
            try { ApplyBoss(); } catch (Exception e) { NoteError(e); }
            try { ApplyDay(); } catch (Exception e) { NoteError(e); }
        }

        private static bool _sessionTouched;

        private static void NoteError(Exception e)
        {
            if (_lastError.Length == 0) _lastError = e.GetType().Name + ": " + e.Message;
        }

        private static void DrainCommands()
        {
            while (true)
            {
                Pending p = null;
                lock (QueueLock)
                {
                    if (Queue.Count > 0) p = Queue.Dequeue();
                }
                if (p == null) return;
                string response;
                try
                {
                    response = Handle(p.Line);
                    _commands++;
                }
                catch (Exception ex)
                {
                    response = Error(ex);
                }
                p.Response = response;
                p.Done.Set();
            }
        }

        private static string Ok()
        {
            JObject o = new JObject();
            o["ok"] = true;
            o["status"] = Status();
            return o.ToString(Formatting.None);
        }

        private static string Error(Exception ex)
        {
            JObject o = new JObject();
            o["ok"] = false;
            o["error"] = ex.Message;
            o["status"] = Status();
            return o.ToString(Formatting.None);
        }

        private static string Handle(string line)
        {
            JObject req = JObject.Parse(line);
            string cmd = (string)req["cmd"];
            if (cmd == "apply")
            {
                JObject st = (JObject)req["state"];
                if (st != null)
                {
                    _infiniteStamina = Bool(st, "infinite_stamina", _infiniteStamina);
                    _invisible = Bool(st, "invisible", _invisible);
                    _bossGod = Bool(st, "boss_god", _bossGod);
                    _powerLock = Bool(st, "power_lock", _powerLock);
                    _moneyLock = Bool(st, "money_lock", _moneyLock);
                    _freezeTime = Bool(st, "freeze_time", _freezeTime);
                    _moneyFloor = ClampDouble(GetDouble(st, "money_floor", _moneyFloor), 0.0, 1e15);
                    _speedMul = (float)ClampDouble(GetDouble(st, "speed", _speedMul), 0.1, 20.0);
                    _dayRate = (float)ClampDouble(GetDouble(st, "day_rate", _dayRate), 0.01, 100.0);
                }
                Tick();
                return Ok();
            }
            if (cmd == "set_currency")
            {
                ShopSystem shop = ShopSystem.Instance;
                if (shop == null) throw new InvalidOperationException("请先进入存档");
                double v = Finite(GetDouble(req, "value", 0.0), 0.0, 1e15);
                shop.SetPlayerCurrency(v);
                return Ok();
            }
            if (cmd == "add_currency")
            {
                ShopSystem shop = ShopSystem.Instance;
                if (shop == null) throw new InvalidOperationException("请先进入存档");
                double delta = GetDouble(req, "value", 0.0);
                if (Double.IsNaN(delta) || Double.IsInfinity(delta)) throw new ArgumentException("数值非法");
                double next = clamp(shop.GetPlayerCurrencyExact() + delta, 0.0, 1e15);
                if (Math.Abs(next - shop.GetPlayerCurrencyExact()) < 0.004) throw new InvalidOperationException("金额超出可修改范围");
                shop.SetPlayerCurrency(next);
                return Ok();
            }
            if (cmd == "set_progress")
            {
                GameManager gm = GameManager.Instance;
                if (gm == null) throw new InvalidOperationException("请先进入存档");
                int level = Convert.ToInt32(req["level"]);
                int[] reqd = (int[])GetField(gm, "expRequiredForLevel");
                if (reqd == null || reqd.Length == 0) throw new ArgumentException("等级数据不可用");
                // maxLevel 是当前债务阶段允许自然升级到的上限，不是等级表的长度。
                // 内存修改允许直接写入等级表中任意等级；超出阶段上限时解锁完整等级表，
                // 避免 maxLevel 恰好等于新等级时 GainExp 因 curLevel >= maxLevel 清空经验。
                if (level < 1 || level > reqd.Length) throw new ArgumentException("等级超出可写入范围 1–" + reqd.Length);
                int exp = Convert.ToInt32(req["exp"]);
                if (exp < 0 || exp >= reqd[level - 1]) throw new ArgumentException("经验需在 0–" + (reqd[level - 1] - 1) + " 之间");
                int maxLevel = Convert.ToInt32(GetField(gm, "maxLevel"));
                if (level > maxLevel) gm.SetMaxLevel(reqd.Length);
                gm.SetLevel(level);
                gm.SetExp(exp);
                return Ok();
            }
            if (cmd == "set_wanted")
            {
                WantedController w = WantedController.Instance;
                if (w == null) throw new InvalidOperationException("请先进入存档");
                int maxStars = Convert.ToInt32(GetField(w, "maxStars"));
                int stars = Convert.ToInt32(req["stars"]);
                if (stars < 0 || stars > maxStars) throw new ArgumentException("通缉等级超出范围");
                // 隐身每帧都会清零通缉；手动写入非零星级时自动关闭隐身，
                // 不再要求用户先找到并关闭隐身开关。
                if (stars > 0) _invisible = false;
                w.SetCurrentWantedLevel(stars);
                if (stars == 0)
                {
                    int ch = Convert.ToInt32(GetField(w, "activeChasers"));
                    while (ch-- > 0) w.StopChasing();
                }
                return Ok();
            }
            if (cmd == "set_difficulty")
            {
                DifficultyManager dm = DifficultyManager.Instance;
                if (dm == null) throw new InvalidOperationException("难度管理器尚未就绪，请先进入存档");
                int value = Convert.ToInt32(req["value"]);
                if (value < 0 || value > 3) throw new ArgumentException("游戏难度必须是 0–3");
                dm.ApplyDifficulty((DifficultyManager.Difficulty)value);
                return Ok();
            }
            if (cmd == "set_time")
            {
                DayNightController dn = DayNightController.Instance;
                if (dn == null) throw new InvalidOperationException("请先进入存档");
                float clock = (float)Finite(GetDouble(req, "clock", 0.0), 0.0, 23.99);
                SetField(dn, "currentTime", clock);
                return Ok();
            }
            if (cmd == "reset")
            {
                ReleaseAll();
                ResetWants();
                return Ok();
            }
            if (cmd == "status" || cmd == "ping") return Ok();
            throw new ArgumentException("未知命令");
        }

        private static void ResetWants()
        {
            _infiniteStamina = false;
            _invisible = false;
            _bossGod = false;
            _powerLock = false;
            _moneyLock = false;
            _freezeTime = false;
            _speedMul = 1f;
            _dayRate = 1f;
        }

        private static void ReleaseAll()
        {
            try { ReleaseStamina(); } catch (Exception e) { NoteError(e); }
            try { ReleaseSpeed(); } catch (Exception e) { NoteError(e); }
            try { ReleaseInvisibility(); } catch (Exception e) { NoteError(e); }
            try { ReleaseDay(); } catch (Exception e) { NoteError(e); }
            _bossTouched = false;
        }

        private static JObject Status()
        {
            JObject s = new JObject();
            s["version"] = Version;
            s["ticks"] = _ticks;
            s["commands"] = _commands;
            s["last_error"] = _lastError;
            s["pipe_thread"] = _pipeThread != null && _pipeThread.IsAlive;
            string scene = "离线";
            try { scene = UnityEngine.SceneManagement.SceneManager.GetActiveScene().name; } catch (Exception) { }
            s["scene"] = scene;
            s["ready"] = GameManager.Instance != null && PlayerManager.Instance != null;
            s["in_game"] = ShopSystem.Instance != null && PlayerManager.Instance != null;
            try
            {
                DifficultyManager dm = DifficultyManager.Instance;
                if (dm != null)
                {
                    // Active 是结构体且含 Unity Localization 类型；通过反射读取可避免引入额外程序集引用。
                    object active = GetField(dm, "<Active>k__BackingField");
                    s["difficulty"] = new JObject
                    {
                        {"current", (int)dm.CurrentDifficulty},
                        {"interest_rate", Convert.ToDouble(GetField(active, "interestRate"))},
                        {"inflation", (bool)GetField(active, "inflation")},
                        {"inflation_rate", Convert.ToDouble(GetField(active, "inflationRate"))},
                        {"starving_rate", Convert.ToDouble(GetField(active, "starvingRate"))},
                        {"item_price", Convert.ToDouble(GetField(active, "itemPrice"))},
                        {"sandbox", (bool)GetField(active, "sandbox")},
                        {"raid_time", Convert.ToDouble(GetField(active, "raidTime"))}
                    };
                }
            }
            catch (Exception ex)
            {
                s["difficulty_error"] = ex.Message;
            }
            s["cheats"] = new JObject
            {
                {"infinite_stamina", _infiniteStamina}, {"invisible", _invisible},
                {"boss_god", _bossGod}, {"power_lock", _powerLock}, {"money_lock", _moneyLock},
                {"money_floor", _moneyFloor}, {"freeze_time", _freezeTime},
                {"speed", _speedMul}, {"day_rate", _dayRate}
            };
            JObject game = new JObject();
            try
            {
                ShopSystem shop = ShopSystem.Instance;
                if (shop != null) game["money"] = shop.GetPlayerCurrencyExact();
                GameManager gm = GameManager.Instance;
                if (gm != null)
                {
                    int level = gm.GetCurLevel();
                    game["level"] = level;
                    game["max_level"] = Convert.ToInt32(GetField(gm, "maxLevel"));
                    game["exp"] = gm.GetCurExp();
                    int[] reqd = (int[])GetField(gm, "expRequiredForLevel");
                    if (reqd != null)
                    {
                        game["level_limit"] = reqd.Length;
                        JArray expTable = new JArray();
                        foreach (int required in reqd) expTable.Add(required);
                        game["exp_table"] = expTable;
                        if (level >= 1 && level <= reqd.Length) game["exp_required"] = reqd[level - 1];
                    }
                }
                ElectricityManager em = ElectricityManager.Instance;
                if (em != null)
                {
                    game["power"] = em.GetCurrentElectricity();
                    game["power_max"] = Convert.ToInt32(GetField(em, "maxElectricity"));
                }
                WantedController w = WantedController.Instance;
                if (w != null)
                {
                    game["wanted"] = w.GetCurrentWantedLevel();
                    game["wanted_max"] = Convert.ToInt32(GetField(w, "maxStars"));
                    game["chasers"] = Convert.ToInt32(GetField(w, "activeChasers"));
                    game["caught"] = w.IsCaught();
                    game["chasing"] = w.IsChasing();
                }
                PlayerController pc = PlayerManager.Instance != null ? PlayerManager.Instance.GetPlayerController() : null;
                if (pc != null)
                {
                    game["stamina"] = Convert.ToDouble(GetField(pc, "currentStamina"));
                    game["max_stamina"] = Convert.ToDouble(GetField(pc, "maxStamina")) * Convert.ToDouble(GetField(pc, "staminaMultiplier"));
                    game["unlimited_stamina"] = (bool)GetField(pc, "unlimitedStaminaActive");
                    game["speed_factor"] = Convert.ToDouble(GetField(pc, "speedFactor"));
                    game["walk_speed"] = Convert.ToDouble(GetField(pc, "walkSpeed"));
                }
                BossFightController boss = PlayerManager.Instance != null ? PlayerManager.Instance.GetBossFightController() : null;
                if (boss != null)
                {
                    game["boss_hp"] = Convert.ToDouble(GetField(boss, "currentHealth"));
                    game["boss_max_hp"] = Convert.ToDouble(GetField(boss, "maxHealth"));
                }
                DayNightController dn = DayNightController.Instance;
                if (dn != null)
                {
                    game["day"] = dn.GetDay();
                    game["clock"] = dn.GetTime();
                    game["seconds_per_hour"] = Convert.ToDouble(GetField(dn, "secondsPerInGameHour"));
                    game["day_running"] = dn.IsDayStarted();
                }
            }
            catch (Exception ex)
            {
                game["read_error"] = ex.Message;
            }
            s["game"] = game;
            return s;
        }

        private static PlayerController PlayerCtl()
        {
            PlayerManager pm = PlayerManager.Instance;
            return pm == null ? null : pm.GetPlayerController();
        }

        private static void ApplyMoney()
        {
            if (!_moneyLock) return;
            ShopSystem shop = ShopSystem.Instance;
            if (shop == null) return;
            if (shop.GetPlayerCurrencyExact() < _moneyFloor - 0.004)
                shop.SetPlayerCurrency(_moneyFloor);
        }

        private static void ApplyPower()
        {
            if (!_powerLock) return;
            ElectricityManager em = ElectricityManager.Instance;
            if (em == null) return;
            int max = Convert.ToInt32(GetField(em, "maxElectricity"));
            int cur = em.GetCurrentElectricity();
            if (cur < max) em.AddElectricity(max - cur);
        }

        private static void ApplyStamina()
        {
            if (!_infiniteStamina)
            {
                if (_staminaPc != null) ReleaseStamina();
                return;
            }
            PlayerController pc = PlayerCtl();
            if (pc == null) return;
            _staminaPc = pc;
            bool active = (bool)GetField(pc, "unlimitedStaminaActive");
            if (!active) pc.ActivateUnlimitedStamina(120f);
            SetField(pc, "curUnlimitedStaminaTime", 120f);
            double current = Convert.ToDouble(GetField(pc, "currentStamina"));
            double max = Convert.ToDouble(GetField(pc, "maxStamina")) * Convert.ToDouble(GetField(pc, "staminaMultiplier"));
            if (current < max) SetField(pc, "currentStamina", (float)max);
        }

        private static void ReleaseStamina()
        {
            if (_staminaPc != null)
            {
                SetField(_staminaPc, "unlimitedStaminaActive", false);
                SetField(_staminaPc, "curUnlimitedStaminaTime", 0f);
                GameObject g = (GameObject)GetField(_staminaPc, "unlimitedStamina");
                if (g != null) g.SetActive(false);
            }
            _staminaPc = null;
        }

        private static void ApplySpeed()
        {
            PlayerController pc = PlayerCtl();
            if (pc == null) { _speedPc = null; _speedApplied = false; return; }
            if (!ReferenceEquals(pc, _speedPc))
            {
                _speedPc = pc;
                _walkBase = Convert.ToSingle(GetField(pc, "walkSpeed"));
                _sprintBase = Convert.ToSingle(GetField(pc, "sprintSpeed"));
                _slowBase = Convert.ToSingle(GetField(pc, "slowWalkSpeed"));
                _speedApplied = false;
            }
            if (Math.Abs(_speedMul - 1f) < 0.0001f)
            {
                if (_speedApplied)
                {
                    SetField(pc, "walkSpeed", _walkBase);
                    SetField(pc, "sprintSpeed", _sprintBase);
                    SetField(pc, "slowWalkSpeed", _slowBase);
                    _speedApplied = false;
                }
                return;
            }
            SetField(pc, "walkSpeed", _walkBase * _speedMul);
            SetField(pc, "sprintSpeed", _sprintBase * _speedMul);
            SetField(pc, "slowWalkSpeed", _slowBase * _speedMul);
            _speedApplied = true;
        }

        private static void ReleaseSpeed()
        {
            if (_speedPc != null && _speedApplied)
            {
                SetField(_speedPc, "walkSpeed", _walkBase);
                SetField(_speedPc, "sprintSpeed", _sprintBase);
                SetField(_speedPc, "slowWalkSpeed", _slowBase);
            }
            _speedApplied = false;
        }

        private static void ApplyInvisibility()
        {
            if (!_invisible)
            {
                if (PoliceCheckBase.Count > 0 || _warningTouched) ReleaseInvisibility();
                return;
            }
            WantedController w = WantedController.Instance;
            if (w != null)
            {
                if (w.GetCurrentWantedLevel() != 0) w.SetCurrentWantedLevel(0);
                int chasers = Convert.ToInt32(GetField(w, "activeChasers"));
                while (chasers-- > 0) w.StopChasing();
                if ((bool)GetField(w, "caught")) SetField(w, "caught", false);
            }
            PoliceNpcController[] police = UnityEngine.Object.FindObjectsOfType<PoliceNpcController>();
            foreach (PoliceNpcController p in police)
            {
                if (p == null) continue;
                int id = p.GetInstanceID();
                if (!PoliceCheckBase.ContainsKey(id)) PoliceCheckBase[id] = Convert.ToSingle(GetField(p, "lastCheckTime"));
                SetField(p, "lastCheckTime", Time.time + 100000f);
                SetField(p, "isChasing", false);
                SetField(p, "isPlayerInFront", false);
                SetField(p, "hasCaughtPlayer", false);
            }
            if (PlayerManager.Instance != null)
            {
                Transform player = PlayerManager.Instance.GetPlayer();
                WarningController[] warnings = UnityEngine.Object.FindObjectsOfType<WarningController>();
                foreach (WarningController wc in warnings)
                {
                    if (wc == null) continue;
                    SetField(wc, "detectedPlayerCount", 0);
                    IList detected = GetField(wc, "detectedObjects") as IList;
                    if (detected != null && player != null)
                    {
                        for (int i = detected.Count - 1; i >= 0; i--)
                        {
                            if (detected[i] is Transform && (Transform)detected[i] == player) detected.RemoveAt(i);
                        }
                    }
                }
                _warningTouched = true;
            }
        }

        private static bool _warningTouched;

        private static void ReleaseInvisibility()
        {
            if (PoliceCheckBase.Count > 0)
            {
                PoliceNpcController[] police = UnityEngine.Object.FindObjectsOfType<PoliceNpcController>();
                foreach (PoliceNpcController p in police)
                {
                    if (p == null) continue;
                    float t;
                    if (PoliceCheckBase.TryGetValue(p.GetInstanceID(), out t)) SetField(p, "lastCheckTime", t);
                }
                PoliceCheckBase.Clear();
            }
            _warningTouched = false;
        }

        private static void ApplyBoss()
        {
            if (!_bossGod)
            {
                _bossTouched = false;
                return;
            }
            PlayerManager pm = PlayerManager.Instance;
            if (pm == null) return;
            BossFightController boss = pm.GetBossFightController();
            if (boss == null) return;
            _boss = boss;
            int hp = Convert.ToInt32(GetField(boss, "currentHealth"));
            int max = Convert.ToInt32(GetField(boss, "maxHealth"));
            if (hp < max)
            {
                SetField(boss, "currentHealth", max);
                try { InvokePrivate(boss, "UpdateUI", new object[0]); } catch (Exception) { }
                _bossTouched = true;
            }
        }

        private static void ApplyDay()
        {
            DayNightController dn = DayNightController.Instance;
            if (dn == null) { _dayCtl = null; _dayApplied = false; return; }
            bool active = _freezeTime || Math.Abs(_dayRate - 1f) > 0.0001f;
            if (!active)
            {
                if (_dayApplied) ReleaseDay();
                return;
            }
            if (!ReferenceEquals(dn, _dayCtl))
            {
                _dayCtl = dn;
                _dayBase = Convert.ToSingle(GetField(dn, "secondsPerInGameHour"));
                _dayApplied = false;
            }
            if (!_dayApplied)
            {
                _dayBase = Convert.ToSingle(GetField(dn, "secondsPerInGameHour"));
                _dayApplied = true;
            }
            SetField(dn, "secondsPerInGameHour", _freezeTime ? 1e9f : _dayBase / _dayRate);
        }

        private static void ReleaseDay()
        {
            if (_dayCtl != null && _dayApplied) SetField(_dayCtl, "secondsPerInGameHour", _dayBase);
            _dayCtl = null;
            _dayApplied = false;
        }

        private static Dictionary<string, FieldInfo> Fields(Type t)
        {
            Dictionary<string, FieldInfo> map;
            if (FieldCache.TryGetValue(t, out map)) return map;
            map = new Dictionary<string, FieldInfo>();
            BindingFlags flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
            foreach (FieldInfo f in t.GetFields(flags)) map[f.Name] = f;
            FieldCache[t] = map;
            return map;
        }

        private static object GetField(object obj, string name)
        {
            FieldInfo f;
            if (obj == null || !Fields(obj.GetType()).TryGetValue(name, out f)) throw new MissingFieldException(obj == null ? "null" : obj.GetType().Name, name);
            return f.GetValue(obj);
        }

        private static void SetField(object obj, string name, object value)
        {
            FieldInfo f;
            if (obj == null || !Fields(obj.GetType()).TryGetValue(name, out f)) throw new MissingFieldException(obj == null ? "null" : obj.GetType().Name, name);
            f.SetValue(obj, value);
        }

        private static void InvokePrivate(object obj, string name, object[] args)
        {
            MethodInfo m = obj.GetType().GetMethod(name, BindingFlags.Instance | BindingFlags.NonPublic);
            if (m == null) throw new MissingMethodException(obj.GetType().Name, name);
            m.Invoke(obj, args);
        }

        private static bool Bool(JObject o, string key, bool current)
        {
            JToken t = o[key];
            if (t == null) return current;
            return t.Value<bool>();
        }

        private static double GetDouble(JObject o, string key, double current)
        {
            JToken t = o[key];
            if (t == null) return current;
            return Convert.ToDouble(((JValue)t).Value, CultureInfo.InvariantCulture);
        }

        private static double ClampDouble(double v, double min, double max)
        {
            return Finite(v, min, max);
        }

        private static double Finite(double v, double min, double max)
        {
            if (Double.IsNaN(v) || Double.IsInfinity(v) || v < min || v > max)
                throw new ArgumentException("数值超出允许范围 " + min.ToString(CultureInfo.InvariantCulture) + "–" + max.ToString(CultureInfo.InvariantCulture));
            return v;
        }

        private static double clamp(double v, double min, double max)
        {
            if (v < min) return min;
            if (v > max) return max;
            return v;
        }
    }
}
