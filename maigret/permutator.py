# License MIT. by balestek https://github.com/balestek
from itertools import permutations


class Permute:
    # n names give about 4 * sum(n!/k!) variants: 11,700 for 6 names, 657,552 for 8
    # and 5.9 million (900 MB) for 9, each of which is then checked on every site.
    MAX_ELEMENTS = 6

    def __init__(self, elements: dict):
        self.separators = ["", "_", "-", "."]
        self.elements = elements

    def gather(self, method: str = "strict" or "all") -> dict:
        if len(self.elements) > self.MAX_ELEMENTS:
            raise ValueError(
                f"Can't permute {len(self.elements)} usernames, "
                f"the limit is {self.MAX_ELEMENTS}"
            )
        permutations_dict = {}
        for i in range(1, len(self.elements) + 1):
            for subset in permutations(self.elements, i):
                if i == 1:
                    if method == "all":
                        permutations_dict[subset[0]] = self.elements[subset[0]]
                        permutations_dict["_" + subset[0]] = self.elements[subset[0]]
                        permutations_dict[subset[0] + "_"] = self.elements[subset[0]]
                else:
                    for separator in self.separators:
                        perm = separator.join(subset)
                        permutations_dict[perm] = self.elements[subset[0]]
                        if separator == "":
                            permutations_dict["_" + perm] = self.elements[subset[0]]
                            permutations_dict[perm + "_"] = self.elements[subset[0]]
        return permutations_dict
