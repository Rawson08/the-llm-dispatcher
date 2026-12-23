using LlmDispatcher;

namespace Dispatcher.Tests;

public class ProbeTests
{
    private static LlmDispatcher.Dispatcher Create(bool enabled) => new(new DispatcherConfig
    {
        LedgerPath = null,
        ProviderConfigs = new() { ["local"] = new ProviderConfig { BaseUrl = "http://127.0.0.1:1/v1", Enabled = enabled } },
        Catalog = [new() { Id = "local/m", Provider = "local", Model = "m", Name = "M", Tier = 1, Price = new(), Context = 1000, MaxOutput = 100, Effort = [] }],
    });

    [Fact]
    public void Readyz_requires_a_usable_model_but_livez_does_not()
    {
        Assert.True(Probes.Check("/livez", Create(false)));
        Assert.False(Probes.Check("/readyz", Create(false)));
        Assert.True(Probes.Check("/readyz", Create(true)));
        Assert.Null(Probes.Check("/health", Create(true)));
    }

    [Fact]
    public void Dry_run_ignores_missing_keys_but_not_disabled_providers()
    {
        ModelSpec Model(string provider) => new() { Id = provider + "/m", Provider = provider, Model = "m", Name = "M", Tier = 1, Price = new(), Effort = [] };
        var d = new LlmDispatcher.Dispatcher(new DispatcherConfig
        {
            LedgerPath = null, AssumeAllProviders = true, Catalog = [Model("keyed"), Model("off")],
            ProviderConfigs = new()
            {
                ["keyed"] = new ProviderConfig { BaseUrl = "http://127.0.0.1:1/v1", ApiKeyEnv = "DISPATCHER_TEST_UNSET_KEY" },
                ["off"] = new ProviderConfig { BaseUrl = "http://127.0.0.1:1/v1", Enabled = false },
            },
        });
        Assert.Equal(["keyed/m"], d.Available().Select(m => m.Id));
    }
}
