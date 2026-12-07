/** The fake network of the tests: any request without a handler fails the test. */
import { setupServer } from "msw/node";

export const server = setupServer();
