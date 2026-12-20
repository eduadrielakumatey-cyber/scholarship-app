// src/pages/Essays.jsx
//
// The student's essay library: write once, reuse for every scholarship.

import EssayEditor from "../components/EssayEditor.jsx";

export default function Essays() {
  return (
    <div className="screen">
      <h1 className="page-title">My essays</h1>
      <p className="page-subtitle">
        Write an essay for any scholarship here, including ones you found somewhere else, like your
        college&apos;s own portal. Paste the prompt, get an AI first draft from your own story, then
        get feedback as you make it yours. Everything saves as you type, and you can reuse each essay
        for other scholarships.
      </p>
      <EssayEditor allowDelete anyPrompt />
    </div>
  );
}
