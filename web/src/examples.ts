// Copied from data/requests, one of each kind the course tests with. A paper given there as
// {"doi": ..., "title": ...} contributes its DOI: the page sends recommended papers as plain text.

export interface Example {
  label: string;
  question: string;
  papers: string[];
}

export const EXAMPLES: Example[] = [
  {
    // data/requests/01_snow_driving.json
    label: "No DOIs",
    question: "umm so like, how do self-driving cars, you know, see the road when it snows?",
    papers: [],
  },
  {
    // data/requests/07_diffusion_good_dois.json
    label: "Good DOIs",
    question: "how do, umm, diffusion models, you know, generate images?",
    papers: ["10.48550/arXiv.2006.11239", "10.48550/arXiv.2112.10752"],
  },
  {
    // data/requests/09_snow_unrelated_and_broken.json
    label: "Unrelated and broken DOIs",
    question: "umm so like, how do self-driving cars, you know, see the road when it snows?",
    papers: ["10.48550/arXiv.1706.03762", "10.48550/arXiv.2101.99999"],
  },
];
