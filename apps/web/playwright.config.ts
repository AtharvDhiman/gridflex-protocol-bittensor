import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir:"./tests",timeout:45000,workers:1,
  use:{baseURL:process.env.GRIDFLEX_TEST_URL??"http://127.0.0.1:3000",browserName:"chromium",
    launchOptions:{args:["--enable-unsafe-swiftshader"]},trace:"retain-on-failure"},
});
