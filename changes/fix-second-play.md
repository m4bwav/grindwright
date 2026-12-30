bump: patch

- references/engine-verify.md: the second Play in one Unity editor can start with the values of the first, so a reading that counts comes from a freshly started editor. Reason: since Unity 6.6 static fields live on by default, and serialized fields of ScriptableObject assets always did (measured in unity-agent, references/play-state.md).
