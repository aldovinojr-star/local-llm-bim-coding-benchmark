# Publish benchmark v2

The original repository at https://github.com/aldovinojr-star/local-llm-bim-coding-benchmark is public. The v2 package is an update, not a new remote. It preserves baseline and adds three configurations.

Unzip this package locally. In a fresh directory clone the existing repository, then copy this package's files into the clone (do not copy a .git directory or delete existing remote contributions):

```bash
mkdir -p ~/AI-Benchmark/repository-v2-update
cd ~/AI-Benchmark/repository-v2-update
unzip ~/Downloads/local-llm-bim-coding-benchmark-v2.zip
git clone https://github.com/aldovinojr-star/local-llm-bim-coding-benchmark.git public-repo
rsync -av --exclude='.git/' local-llm-bim-coding-benchmark-v2/ public-repo/
cd public-repo
git status --short
git add .
git diff --cached --stat
git commit -m "Add 128K comparative benchmark and Splash Glimmer runs"
git push
```

Review the staged diff before commit and push, and confirm GitHub shows the five runs before sharing the updated Reddit post. If Git credentials are needed, authenticate on your own Mac. No repository-wide license has been assigned, since the maintainer has not yet selected one. Choose a license and confirm rights before accepting public contributions. Public visibility alone is not an open-source license.
