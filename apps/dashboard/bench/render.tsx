import { renderToString } from "react-dom/server";

import { Bench } from "./bench";

export const html = renderToString(<Bench />);
