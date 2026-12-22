using System.Text.Json;
using LlmDispatcher;
using LlmDispatcher.Providers;

namespace Dispatcher.Tests;

public class ProviderBodyTests
{
    [Fact]
    public void Body_sends_only_openai_fields_and_renames_max_tokens()
    {
        var provider = OpenAICompatibleProvider.Custom("foundry", new ProviderConfig { BaseUrl = "http://127.0.0.1:1/v1", UseMaxCompletionTokens = true });
        var spec = new ModelSpec { Id = "foundry/m", Provider = "foundry", Model = "m", Name = "M", Effort = ["low"] };
        var req = new ChatRequest { MaxTokens = 200, Messages = [new ChatMessage { Role = "user", Content = JsonSerializer.SerializeToElement("hi") }] };

        var body = provider.Body(req, spec, "low", stream: false);

        Assert.Equal(["max_completion_tokens", "messages", "model", "reasoning_effort", "stream"], body.Select(p => p.Key).Order());
        Assert.Equal(["content", "role"], body["messages"]![0]!.AsObject().Select(p => p.Key).Order());
    }
}
