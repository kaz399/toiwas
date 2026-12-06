const std = @import("std");

pub fn build(b: *std.Build) void {
    const module = b.createModule(.{
        .root_source_file = b.path("main.zig"),
        .target = b.resolveTargetQuery(.{
            .cpu_arch = .wasm32,
            .os_tag = .freestanding,
        }),
        .optimize = .ReleaseSmall,
    });
    module.export_symbol_names = &.{"run"};

    const guest = b.addExecutable(.{
        .name = "main",
        .root_module = module,
    });
    guest.entry = .disabled;
    b.installArtifact(guest);
}
