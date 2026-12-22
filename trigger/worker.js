// Starts the site workflow every Monday, so that the demo reads riksdagen's
// current text. GitHub turns off schedules in public repositories that have had
// no activity for 60 days. A workflow started from outside has no schedule to
// turn off.
// Deploy from this folder with `npx wrangler deploy`. The token is a Worker
// secret named GITHUB_TOKEN: a fine-grained token with Actions read and write on
// this one repository.

const REPO = "MartinBlomqvistDev/sfs-parser";
const WORKFLOW = "site.yml";

export default {
  async scheduled(event, env) {
    const response = await fetch(
      `https://api.github.com/repos/${REPO}/actions/workflows/${WORKFLOW}/dispatches`,
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${env.GITHUB_TOKEN}`,
          Accept: "application/vnd.github+json",
          "X-GitHub-Api-Version": "2022-11-28",
          "User-Agent": "sfs-parser-trigger",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ ref: "main" }),
      },
    );
    if (!response.ok) {
      throw new Error(`dispatch failed: ${response.status} ${await response.text()}`);
    }
    console.log(`dispatched ${WORKFLOW} at ${new Date().toISOString()}`);
  },
};
