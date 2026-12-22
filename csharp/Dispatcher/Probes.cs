namespace LlmDispatcher;

/// <summary>Kubernetes-style probes, served without DISPATCHER_API_KEY.</summary>
public static class Probes
{
    /// <summary>Whether the probe passes, or null when the path is not a probe.</summary>
    public static bool? Check(string? path, Dispatcher dispatcher) => path switch
    {
        "/livez" => true,
        "/readyz" => dispatcher.Available().Count > 0,
        _ => null,
    };
}
