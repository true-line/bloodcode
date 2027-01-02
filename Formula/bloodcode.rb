# Builds from source, because there is no release yet: brew install --HEAD true-line/bloodcode/bloodcode
class Bloodcode < Formula
  desc "Native code editor written in the Blood language"
  homepage "https://github.com/true-line/bloodcode"
  # Set HOMEBREW_BLOODCODE_BRANCH to build another branch.
  head "https://github.com/true-line/bloodcode.git", branch: ENV.fetch("HOMEBREW_BLOODCODE_BRANCH", "main")

  depends_on arch: :arm64
  depends_on macos: :sequoia
  # Runs extensions, in a process that starts when a file needs one.
  depends_on "node"

  # The version that workspace.blood pins. Only needed to build.
  resource "blood" do
    url "https://github.com/anomalyco/blood/releases/download/v0.0.28/blood-0.0.28-macos-arm64.tar.gz"
    sha256 "67037f4b13d6e8eacfd9f320dac2a02f9f6fe393263bed06d02ba281db2d9ee1"
  end

  # VS Code's grammars, which colour the text. Its NOTICE has the licence of each.
  resource "grammars" do
    url "https://registry.npmjs.org/tm-grammars/-/tm-grammars-1.34.8.tgz"
    sha256 "873329b021d1cc0e83f94ddcde783cf902580e103ea4ce897459908af9557b06"
  end

  def install
    # `brew upgrade` can build new source with a formula that is a day old.
    pinned = (buildpath/"workspace.blood").read[/toolchain: "([^"]+)"/, 1]
    if resource("blood").url.exclude?("/v#{pinned}/")
      odie "This formula is out of date. Run: brew update && brew upgrade --fetch-HEAD bloodcode"
    end

    resource("blood").stage do
      blood = Pathname.pwd/"blood"
      # Homebrew's home is in the build folder, where Blood refuses to put its cache.
      ENV["BLOOD_CACHE_DIR"] = Pathname.pwd/"cache"
      cd(buildpath) { system blood, "build", "bloodcode.main", "--release", "-o", buildpath/"bloodcode-program" }
    end
    libexec.install "bloodcode-program" => "bloodcode"
    pkgshare.install "shell", "tools/agentbox"
    resource("grammars").stage do
      (pkgshare/"grammars").install Dir["grammars/*.json"], "NOTICE"
    end
    # VS Code's extension host and its own extensions, from its source.
    system "sh", "tools/exthost/build.sh", pkgshare/"exthost"
    # The paths in opt stay valid for windows that are open during an upgrade.
    (bin/"bloodcode").write <<~SH
      #!/bin/sh
      # Opens this folder, or the file or folder given.
      if [ $# -eq 0 ]; then
        set -- "$PWD"
      elif [ "$1" = terminal ]; then
        # Lends this terminal to an agent. A folder of that name is ./terminal.
        exec "#{opt_libexec}/bloodcode" "$@"
      elif [ -d "$1" ]; then
        folder=$(CDPATH= cd -- "$1" && pwd) || exit
        shift
        set -- "$folder" "$@"
      fi
      exec "#{opt_libexec}/bloodcode" --integration "#{opt_pkgshare}/shell" --host "#{opt_pkgshare}/exthost/host.mjs" "$@"
    SH
  end

  def caveats
    <<~EOS
      The terminal runs bzsh if Homebrew installed it, and /bin/zsh otherwise:
        brew tap true-line/bzsh https://github.com/true-line/bzsh
        brew install --HEAD true-line/bzsh/bzsh
      Update BloodCode with:
        brew update && brew upgrade --fetch-HEAD bloodcode
    EOS
  end

  test do
    assert_path_exists pkgshare/"grammars/typescript.json"
    assert_path_exists pkgshare/"exthost/host.mjs"
    assert_path_exists pkgshare/"exthost/extensions/typescript-language-features/package.json"
    assert_match "usage: bloodcode", shell_output("#{bin}/bloodcode --unknown 2>&1", 2)
  end
end
